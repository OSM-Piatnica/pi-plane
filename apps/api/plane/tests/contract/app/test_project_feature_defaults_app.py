# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

import pytest
from rest_framework import status

from plane.db.models import Intake, Project, User, WorkspaceMember
from plane.utils.project_feature_defaults import PROJECT_FEATURE_DEFAULTS


def created_features(response):
    project = Project.objects.get(pk=response.data["id"])
    return {key: getattr(project, key) for key in PROJECT_FEATURE_DEFAULTS}


@pytest.mark.contract
class TestProjectFeatureDefaults:
    def workspace_url(self, workspace):
        return f"/api/workspaces/{workspace.slug}/"

    def projects_url(self, workspace):
        return f"/api/workspaces/{workspace.slug}/projects/"

    @pytest.mark.django_db
    def test_workspace_reports_every_switch(self, session_client, workspace):
        response = session_client.get(self.workspace_url(workspace))

        assert response.data["project_feature_defaults"] == PROJECT_FEATURE_DEFAULTS

    @pytest.mark.django_db
    def test_admin_changes_one_switch_at_a_time(self, session_client, workspace):
        for change in ({"cycle_view": True}, {"module_view": False}):
            response = session_client.patch(
                self.workspace_url(workspace), {"project_feature_defaults": change}, format="json"
            )
            assert response.status_code == status.HTTP_200_OK

        workspace.refresh_from_db()
        assert workspace.project_feature_defaults == {"cycle_view": True, "module_view": False}

    @pytest.mark.django_db
    @pytest.mark.parametrize("value", [{"unknown": True}, {"cycle_view": "yes"}, ["cycle_view"]])
    def test_invalid_defaults_are_refused(self, session_client, workspace, value):
        response = session_client.patch(
            self.workspace_url(workspace), {"project_feature_defaults": value}, format="json"
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    @pytest.mark.django_db
    def test_member_cannot_change_defaults(self, api_client, workspace):
        member = User.objects.create(email="member@example.com", username="member")
        WorkspaceMember.objects.create(workspace=workspace, member=member, role=15)
        api_client.force_authenticate(user=member)

        response = api_client.patch(
            self.workspace_url(workspace), {"project_feature_defaults": {"cycle_view": True}}, format="json"
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    @pytest.mark.django_db
    def test_new_project_takes_the_defaults(self, session_client, workspace):
        workspace.project_feature_defaults = {"cycle_view": True, "intake_view": True}
        workspace.save()

        response = session_client.post(self.projects_url(workspace), {"name": "A", "identifier": "A"}, format="json")

        assert response.status_code == status.HTTP_201_CREATED
        assert created_features(response) == {**PROJECT_FEATURE_DEFAULTS, "cycle_view": True, "intake_view": True}
        assert Intake.objects.filter(project_id=response.data["id"], is_default=True).count() == 1

    @pytest.mark.django_db
    def test_a_sent_value_wins(self, session_client, workspace):
        workspace.project_feature_defaults = {"intake_view": True}
        workspace.save()

        response = session_client.post(
            self.projects_url(workspace),
            {"name": "A", "identifier": "A", "module_view": False, "inbox_view": False},
            format="json",
        )

        features = created_features(response)
        assert features["module_view"] is False
        assert features["intake_view"] is False
        assert not Intake.objects.filter(project_id=response.data["id"]).exists()

    @pytest.mark.django_db
    def test_inbox_view_turns_intake_on(self, session_client, workspace):
        response = session_client.post(
            self.projects_url(workspace), {"name": "A", "identifier": "A", "inbox_view": True}, format="json"
        )

        assert created_features(response)["intake_view"] is True
        assert Intake.objects.filter(project_id=response.data["id"], is_default=True).exists()

    @pytest.mark.django_db
    def test_public_api_applies_the_same_defaults(self, api_key_client, workspace):
        workspace.project_feature_defaults = {"cycle_view": True, "module_view": False}
        workspace.save()

        response = api_key_client.post(
            f"/api/v1/workspaces/{workspace.slug}/projects/", {"name": "A", "identifier": "A"}, format="json"
        )

        assert response.status_code == status.HTTP_201_CREATED
        assert created_features(response) == {**PROJECT_FEATURE_DEFAULTS, "cycle_view": True, "module_view": False}
