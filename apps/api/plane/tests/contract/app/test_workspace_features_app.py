# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Contract tests for the workspace feature switches.

My tasks, Approvals, Initiatives, the wiki and ``raci`` are the features built so far.
The tests of the mechanism make ``demo_feature`` the only available feature for their own duration,
so they do not change when another feature is built.
"""

from unittest import mock
from uuid import uuid4

import pytest
from django.db import IntegrityError, connection
from django.test.utils import CaptureQueriesContext
from rest_framework import status
from rest_framework.test import APIClient

from plane.db.models import User, Workspace, WorkspaceFeature, WorkspaceMember
from plane.utils import workspace_features
from plane.utils.workspace_features import WORKSPACE_FEATURES, enabled_workspace_feature_keys, set_workspace_feature

URL = "/api/workspaces/{slug}/features/"
WORKSPACES_URL = "/api/users/me/workspaces/"


def _client(workspace, role):
    unique = uuid4().hex[:8]
    user = User.objects.create(email=f"feature-{role}-{unique}@plane.so", username=f"feature_{role}_{unique}")
    if workspace is not None:
        WorkspaceMember.objects.create(workspace=workspace, member=user, role=role, is_active=True)
    client = APIClient()
    client.force_authenticate(user=user)
    return client


@pytest.fixture
def demo_feature_available(monkeypatch):
    # every real feature stops being available, and the made-up one is added as the only available feature
    for key in [*workspace_features.WORKSPACE_FEATURES, "demo_feature"]:
        monkeypatch.setitem(workspace_features.WORKSPACE_FEATURES, key, key == "demo_feature")


@pytest.mark.contract
@pytest.mark.django_db
class TestWorkspaceFeaturesAsShipped:
    """My tasks (Lite), Approvals, Initiatives, the wiki and RACI are built and can be switched; nothing else can."""

    def test_known_keys_and_available_ones(self):
        assert set(WORKSPACE_FEATURES) == {"lite", "approvals", "initiatives", "wiki", "raci"}
        assert [key for key, available in WORKSPACE_FEATURES.items() if available] == [
            "lite",
            "approvals",
            "initiatives",
            "wiki",
            "raci",
        ]

    def test_read_lists_the_available_features_off_by_default(self, session_client, workspace):
        response = session_client.get(URL.format(slug=workspace.slug))

        assert response.status_code == status.HTTP_200_OK
        assert response.data == {"lite": False, "approvals": False, "initiatives": False, "wiki": False, "raci": False}

    def test_initiatives_can_be_switched_on(self, session_client, workspace):
        response = session_client.patch(URL.format(slug=workspace.slug), {"initiatives": True}, format="json")

        assert response.status_code == status.HTTP_200_OK
        assert response.data == {"lite": False, "approvals": False, "initiatives": True, "wiki": False, "raci": False}
        assert [row["enabled_features"] for row in session_client.get(WORKSPACES_URL).data] == [["initiatives"]]

    def test_lite_can_be_switched_on(self, session_client, workspace):
        response = session_client.patch(URL.format(slug=workspace.slug), {"lite": True}, format="json")

        assert response.status_code == status.HTTP_200_OK
        assert response.data == {"lite": True, "approvals": False, "initiatives": False, "wiki": False, "raci": False}
        assert [row["enabled_features"] for row in session_client.get(WORKSPACES_URL).data] == [["lite"]]

    def test_approvals_can_be_switched_on(self, session_client, workspace):
        response = session_client.patch(URL.format(slug=workspace.slug), {"approvals": True}, format="json")

        assert response.status_code == status.HTTP_200_OK
        assert response.data == {"lite": False, "approvals": True, "initiatives": False, "wiki": False, "raci": False}
        assert [row["enabled_features"] for row in session_client.get(WORKSPACES_URL).data] == [["approvals"]]

    def test_unavailable_feature_cannot_be_switched_on(self, session_client, workspace, monkeypatch):
        # a key that is known but not built; whatever is built today, this one is not
        monkeypatch.setitem(workspace_features.WORKSPACE_FEATURES, "demo_feature", False)

        response = session_client.patch(URL.format(slug=workspace.slug), {"demo_feature": True}, format="json")

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "demo_feature" in response.data
        assert not WorkspaceFeature.objects.filter(workspace=workspace).exists()

    def test_row_of_an_unavailable_feature_is_not_reported(self, session_client, workspace):
        WorkspaceFeature.objects.create(workspace=workspace, key="demo_feature", is_enabled=True)

        assert enabled_workspace_feature_keys(workspace) == []
        response = session_client.get(WORKSPACES_URL)
        assert response.status_code == status.HTTP_200_OK
        assert [row["enabled_features"] for row in response.data] == [[]]


@pytest.mark.contract
@pytest.mark.django_db
@pytest.mark.usefixtures("demo_feature_available")
class TestWorkspaceFeatureSwitches:
    def test_default_is_off(self, session_client, workspace):
        response = session_client.get(URL.format(slug=workspace.slug))

        assert response.status_code == status.HTTP_200_OK
        assert response.data == {"demo_feature": False}
        assert not WorkspaceFeature.objects.filter(workspace=workspace).exists()

    @pytest.mark.parametrize("role", [20, 15, 5])
    def test_every_member_reads(self, workspace, role):
        WorkspaceFeature.objects.create(workspace=workspace, key="demo_feature", is_enabled=True)

        response = _client(workspace, role).get(URL.format(slug=workspace.slug))

        assert response.status_code == status.HTTP_200_OK
        assert response.data == {"demo_feature": True}

    def test_non_member_cannot_read(self, workspace):
        response = _client(None, 20).get(URL.format(slug=workspace.slug))

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_anonymous_cannot_read(self, api_client, workspace):
        response = api_client.get(URL.format(slug=workspace.slug))

        assert response.status_code in (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN)

    def test_admin_switches_on_and_off(self, session_client, workspace):
        url = URL.format(slug=workspace.slug)

        response = session_client.patch(url, {"demo_feature": True}, format="json")
        assert response.status_code == status.HTTP_200_OK
        assert response.data == {"demo_feature": True}
        assert session_client.get(url).data == {"demo_feature": True}

        response = session_client.patch(url, {"demo_feature": False}, format="json")
        assert response.status_code == status.HTTP_200_OK
        assert response.data == {"demo_feature": False}
        # one row per workspace and key, updated in place
        assert WorkspaceFeature.objects.filter(workspace=workspace, key="demo_feature").count() == 1

    @pytest.mark.parametrize("role", [15, 5])
    def test_member_and_guest_cannot_switch(self, workspace, role):
        response = _client(workspace, role).patch(
            URL.format(slug=workspace.slug), {"demo_feature": True}, format="json"
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert not WorkspaceFeature.objects.filter(workspace=workspace).exists()

    def test_admin_of_another_workspace_cannot_switch(self, workspace, create_user):
        other = Workspace.objects.create(name="Other", owner=create_user, slug="other-workspace")

        response = _client(other, 20).patch(URL.format(slug=workspace.slug), {"demo_feature": True}, format="json")

        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert not WorkspaceFeature.objects.filter(workspace=workspace).exists()

    @pytest.mark.parametrize(
        "payload",
        [
            {"unknown_feature": True},
            {"initiatives": "yes"},
            {"initiatives": 1},
            {"initiatives": None},
            {},
            ["initiatives"],
        ],
    )
    def test_invalid_payload_is_rejected(self, session_client, workspace, payload):
        response = session_client.patch(URL.format(slug=workspace.slug), payload, format="json")

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert not WorkspaceFeature.objects.filter(workspace=workspace).exists()

    def test_one_wrong_entry_saves_nothing(self, session_client, workspace):
        response = session_client.patch(
            URL.format(slug=workspace.slug), {"demo_feature": True, "unknown_feature": True}, format="json"
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert set(response.data) == {"unknown_feature"}
        assert not WorkspaceFeature.objects.filter(workspace=workspace).exists()

    def test_switch_is_per_workspace(self, session_client, workspace, create_user):
        other = Workspace.objects.create(name="Other", owner=create_user, slug="other-workspace")
        WorkspaceMember.objects.create(workspace=other, member=create_user, role=20)

        session_client.patch(URL.format(slug=workspace.slug), {"demo_feature": True}, format="json")

        assert session_client.get(URL.format(slug=other.slug)).data == {"demo_feature": False}

    def test_workspace_payload_lists_enabled_features(self, session_client, workspace):
        assert [row["enabled_features"] for row in session_client.get(WORKSPACES_URL).data] == [[]]

        session_client.patch(URL.format(slug=workspace.slug), {"demo_feature": True}, format="json")

        assert [row["enabled_features"] for row in session_client.get(WORKSPACES_URL).data] == [["demo_feature"]]

    def test_guest_sees_enabled_features_in_the_workspace_payload(self, workspace):
        WorkspaceFeature.objects.create(workspace=workspace, key="demo_feature", is_enabled=True)

        response = _client(workspace, 5).get(WORKSPACES_URL)

        assert response.status_code == status.HTTP_200_OK
        assert [row["enabled_features"] for row in response.data] == [["demo_feature"]]

    def test_enabled_features_cannot_be_written_through_the_workspace(self, session_client, workspace):
        response = session_client.patch(
            f"/api/workspaces/{workspace.slug}/", {"enabled_features": ["demo_feature"]}, format="json"
        )

        assert response.status_code == status.HTTP_200_OK
        assert not WorkspaceFeature.objects.filter(workspace=workspace).exists()

    def test_lost_create_race_updates_the_row_instead_of_failing(self, workspace):
        # the other admin's request created the row between our lookup and our insert
        WorkspaceFeature.objects.create(workspace=workspace, key="demo_feature", is_enabled=False)

        with mock.patch.object(WorkspaceFeature.objects, "update_or_create", side_effect=IntegrityError):
            set_workspace_feature(workspace, "demo_feature", True)

        rows = WorkspaceFeature.objects.filter(workspace=workspace, key="demo_feature")
        assert rows.count() == 1
        assert rows.get().is_enabled is True

    def test_workspace_lists_read_the_switches_in_one_query(self, session_client, workspace, create_user):
        url = WORKSPACES_URL
        WorkspaceFeature.objects.create(workspace=workspace, key="demo_feature", is_enabled=True)
        with CaptureQueriesContext(connection) as one_workspace:
            response = session_client.get(url)
        assert response.status_code == status.HTTP_200_OK

        for index in range(2):
            other = Workspace.objects.create(name=f"Other {index}", owner=create_user, slug=f"other-workspace-{index}")
            WorkspaceMember.objects.create(workspace=other, member=create_user, role=20)
            WorkspaceFeature.objects.create(workspace=other, key="demo_feature", is_enabled=True)
        with CaptureQueriesContext(connection) as three_workspaces:
            response = session_client.get(url)

        assert response.status_code == status.HTTP_200_OK
        assert [row["enabled_features"] for row in response.data] == [["demo_feature"]] * 3
        assert len(three_workspaces.captured_queries) == len(one_workspace.captured_queries)
