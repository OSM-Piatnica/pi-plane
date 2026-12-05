# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Contract tests for the default app per workspace role (E4)."""

from unittest import mock
from uuid import uuid4

import pytest
from django.db import IntegrityError
from rest_framework import status
from rest_framework.test import APIClient

from plane.db.models import User, Workspace, WorkspaceFeature, WorkspaceMember, WorkspaceRoleDefaultApp
from plane.utils.workspace_default_apps import set_role_default_app

URL = "/api/workspaces/{slug}/default-apps/"


def _client(workspace, role):
    unique = uuid4().hex[:8]
    user = User.objects.create(email=f"default-app-{role}-{unique}@plane.so", username=f"default_app_{role}_{unique}")
    if workspace is not None:
        WorkspaceMember.objects.create(workspace=workspace, member=user, role=role, is_active=True)
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def _switch_on(workspace, *keys):
    for key in keys:
        WorkspaceFeature.objects.create(workspace=workspace, key=key, is_enabled=True)


@pytest.mark.contract
@pytest.mark.django_db
class TestReadDefaultApps:
    def test_nothing_set_by_default(self, session_client, workspace):
        response = session_client.get(URL.format(slug=workspace.slug))

        assert response.status_code == status.HTTP_200_OK
        assert response.data["role"] == "admin"
        assert response.data["default_app"] is None
        assert response.data["role_defaults"] == {"admin": None, "member": None, "guest": None}

    def test_options_follow_the_feature_switches(self, session_client, workspace):
        url = URL.format(slug=workspace.slug)
        assert session_client.get(url).data["options"] == {
            "admin": ["projects"],
            "member": ["projects"],
            "guest": ["projects"],
        }

        _switch_on(workspace, "lite", "initiatives")

        assert session_client.get(url).data["options"] == {
            "admin": ["projects", "lite", "initiatives"],
            "member": ["projects", "lite", "initiatives"],
            "guest": ["projects", "lite"],
        }

    def test_member_and_guest_read_what_applies_to_them_only(self, workspace):
        _switch_on(workspace, "lite")
        set_role_default_app(workspace, 5, "lite")
        set_role_default_app(workspace, 15, "projects")

        guest = _client(workspace, 5).get(URL.format(slug=workspace.slug))
        member = _client(workspace, 15).get(URL.format(slug=workspace.slug))

        assert guest.status_code == status.HTTP_200_OK
        assert guest.data == {"role": "guest", "default_app": "lite"}
        assert member.status_code == status.HTTP_200_OK
        assert member.data == {"role": "member", "default_app": "projects"}

    def test_default_of_an_app_switched_off_later_reads_as_none(self, workspace):
        _switch_on(workspace, "lite")
        set_role_default_app(workspace, 5, "lite")
        WorkspaceFeature.objects.filter(workspace=workspace, key="lite").update(is_enabled=False)

        response = _client(workspace, 5).get(URL.format(slug=workspace.slug))

        assert response.status_code == status.HTTP_200_OK
        assert response.data["default_app"] is None
        # the row stays and applies again when the feature is back
        assert WorkspaceRoleDefaultApp.objects.get(workspace=workspace, role=5).app == "lite"
        WorkspaceFeature.objects.filter(workspace=workspace, key="lite").update(is_enabled=True)
        assert _client(workspace, 5).get(URL.format(slug=workspace.slug)).data["default_app"] == "lite"

    def test_admin_sees_the_usable_defaults_of_every_role(self, session_client, workspace):
        _switch_on(workspace, "lite")
        set_role_default_app(workspace, 5, "lite")
        set_role_default_app(workspace, 20, "projects")

        response = session_client.get(URL.format(slug=workspace.slug))

        assert response.data["role_defaults"] == {"admin": "projects", "member": None, "guest": "lite"}
        assert response.data["default_app"] == "projects"

    def test_defaults_are_per_workspace(self, session_client, workspace, create_user):
        _switch_on(workspace, "lite")
        set_role_default_app(workspace, 5, "lite")
        other = Workspace.objects.create(name="Other", owner=create_user, slug="other-workspace")
        WorkspaceMember.objects.create(workspace=other, member=create_user, role=20)

        response = session_client.get(URL.format(slug=other.slug))

        assert response.data["role_defaults"] == {"admin": None, "member": None, "guest": None}

    def test_non_member_cannot_read(self, workspace):
        response = _client(None, 20).get(URL.format(slug=workspace.slug))

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_anonymous_cannot_read(self, api_client, workspace):
        response = api_client.get(URL.format(slug=workspace.slug))

        assert response.status_code in (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN)


@pytest.mark.contract
@pytest.mark.django_db
class TestWriteDefaultApps:
    def test_admin_sets_and_clears_a_role_default(self, session_client, workspace):
        _switch_on(workspace, "lite")
        url = URL.format(slug=workspace.slug)

        response = session_client.patch(url, {"guest": "lite"}, format="json")
        assert response.status_code == status.HTTP_200_OK
        assert response.data["role_defaults"] == {"admin": None, "member": None, "guest": "lite"}
        assert _client(workspace, 5).get(url).data["default_app"] == "lite"

        response = session_client.patch(url, {"guest": None}, format="json")
        assert response.status_code == status.HTTP_200_OK
        assert response.data["role_defaults"]["guest"] is None
        # one row per workspace and role, updated in place
        assert WorkspaceRoleDefaultApp.objects.filter(workspace=workspace, role=5).count() == 1

    def test_several_roles_in_one_request(self, session_client, workspace):
        _switch_on(workspace, "lite", "initiatives")

        response = session_client.patch(
            URL.format(slug=workspace.slug), {"member": "initiatives", "guest": "lite"}, format="json"
        )

        assert response.status_code == status.HTTP_200_OK
        assert response.data["role_defaults"] == {"admin": None, "member": "initiatives", "guest": "lite"}

    def test_a_role_not_in_the_request_is_left_alone(self, session_client, workspace):
        _switch_on(workspace, "lite")
        set_role_default_app(workspace, 5, "lite")

        response = session_client.patch(URL.format(slug=workspace.slug), {"member": "projects"}, format="json")

        assert response.data["role_defaults"] == {"admin": None, "member": "projects", "guest": "lite"}

    @pytest.mark.parametrize("role", [15, 5])
    def test_member_and_guest_cannot_write(self, workspace, role):
        _switch_on(workspace, "lite")

        response = _client(workspace, role).patch(URL.format(slug=workspace.slug), {"guest": "lite"}, format="json")

        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert not WorkspaceRoleDefaultApp.objects.filter(workspace=workspace).exists()

    def test_admin_of_another_workspace_cannot_write(self, workspace, create_user):
        other = Workspace.objects.create(name="Other", owner=create_user, slug="other-workspace")

        response = _client(other, 20).patch(URL.format(slug=workspace.slug), {"guest": "projects"}, format="json")

        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert not WorkspaceRoleDefaultApp.objects.filter(workspace=workspace).exists()

    def test_app_behind_a_switch_that_is_off_is_rejected(self, session_client, workspace):
        response = session_client.patch(URL.format(slug=workspace.slug), {"guest": "lite"}, format="json")

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data == {"guest": "This app is not enabled in the workspace"}
        assert not WorkspaceRoleDefaultApp.objects.filter(workspace=workspace).exists()

    def test_initiatives_is_rejected_for_guests(self, session_client, workspace):
        _switch_on(workspace, "initiatives")

        response = session_client.patch(URL.format(slug=workspace.slug), {"guest": "initiatives"}, format="json")

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data == {"guest": "This app is not available for this role"}

    @pytest.mark.parametrize(
        "payload",
        [
            {"owner": "projects"},  # unknown role
            {"guest": "approvals"},  # unknown app
            {"guest": 5},
            {"guest": ["projects"]},
            {"guest": ""},
            {},
            ["guest"],
        ],
    )
    def test_invalid_payload_is_rejected(self, session_client, workspace, payload):
        response = session_client.patch(URL.format(slug=workspace.slug), payload, format="json")

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert not WorkspaceRoleDefaultApp.objects.filter(workspace=workspace).exists()

    def test_one_wrong_entry_saves_nothing(self, session_client, workspace):
        response = session_client.patch(
            URL.format(slug=workspace.slug), {"member": "projects", "guest": "lite"}, format="json"
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert set(response.data) == {"guest"}
        assert not WorkspaceRoleDefaultApp.objects.filter(workspace=workspace).exists()

    def test_lost_create_race_updates_the_row_instead_of_failing(self, workspace):
        WorkspaceRoleDefaultApp.objects.create(workspace=workspace, role=5, app=None)

        with mock.patch.object(WorkspaceRoleDefaultApp.objects, "update_or_create", side_effect=IntegrityError):
            set_role_default_app(workspace, 5, "projects")

        rows = WorkspaceRoleDefaultApp.objects.filter(workspace=workspace, role=5)
        assert rows.count() == 1
        assert rows.get().app == "projects"
