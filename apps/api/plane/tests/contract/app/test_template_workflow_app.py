# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""
The acceptance workflow of a work item template through its endpoints: a template names a group per step, applying
it in a project lists who may approve each step there, and a work item created with the chosen approvers gets that
workflow instead of the default step. The pure part is in ``tests/unit/utils/test_template_workflow.py``.
"""

import datetime
from unittest import mock

import pytest
from django.utils import timezone
from rest_framework import status

from plane.db.models import ApprovalStep, IssueTypeKind, ProjectMember, UserGroup, UserGroupMember
from plane.tests.contract.app.test_approval_app import _client, _person, _project
from plane.utils.project_issue_types import ensure_project_kind_type


@pytest.fixture(autouse=True)
def _no_broker(db):
    with mock.patch("plane.db.mixins.soft_delete_related_objects.delay"):
        yield


@pytest.fixture
def project(workspace, create_user):
    return _project(workspace, create_user)


@pytest.fixture
def approval_type(project):
    return ensure_project_kind_type(project, IssueTypeKind.APPROVAL)


def _group(workspace, name, *members):
    group = UserGroup.objects.create(workspace=workspace, name=name)
    for user in members:
        UserGroupMember.objects.create(workspace=workspace, group=group, user=user)
    return group


def _template(client, workspace, workflow, name="Akceptacja opakowania"):
    return client.post(
        f"/api/workspaces/{workspace.slug}/work-item-templates/",
        {"name": name, "payload": {"workflow": workflow}},
        format="json",
    )


@pytest.mark.contract
class TestTemplateWorkflow:
    def test_a_template_resolves_the_people_who_may_approve_each_step(self, workspace, project, create_user):
        technolog = _person(workspace, project, "technolog@acceptance.test")
        outsider = _person(workspace, project, "outsider@acceptance.test")
        ProjectMember.objects.filter(project=project, member=outsider).update(is_active=False)
        group = _group(workspace, "Technolodzy", technolog, outsider)
        empty = _group(workspace, "Pusta")
        client = _client(create_user)

        created = _template(
            client,
            workspace,
            [
                {"key": "a", "name": "Technolog", "approver_group_id": str(group.id), "due_offset_days": 3},
                {"key": "b", "name": "Prawne", "approver_group_id": str(empty.id)},
            ],
        )
        assert created.status_code == status.HTTP_201_CREATED, created.data

        response = client.get(
            f"/api/workspaces/{workspace.slug}/work-item-templates/{created.data['id']}/?for_project={project.id}"
        )
        first, second = response.data["resolved_payload"]["workflow"]
        assert [person["id"] for person in first["candidates"]] == [str(technolog.id)]
        assert first["unresolved"] is False
        assert second["unresolved"] is True

    def test_a_template_with_a_workflow_has_no_type_of_its_own(self, workspace, project, create_user, approval_type):
        group = _group(workspace, "Technolodzy")
        response = _client(create_user).post(
            f"/api/workspaces/{workspace.slug}/work-item-templates/",
            {
                "name": "Z typem",
                "payload": {
                    "type_id": str(approval_type.id),
                    "workflow": [{"key": "a", "name": "A", "approver_group_id": str(group.id)}],
                },
            },
            format="json",
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_a_step_needs_an_existing_group(self, workspace, create_user):
        response = _template(_client(create_user), workspace, [{"key": "a", "name": "A", "approver_group_id": "nope"}])
        assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.contract
class TestCreateWithWorkflow:
    def _entries(self, group, technolog, prawnik):
        return [
            {
                "key": "a",
                "name": "Technolog",
                "approver_id": str(technolog.id),
                "approver_group_id": str(group.id),
                "due_offset_days": 3,
            },
            {"key": "b", "name": "Prawne", "approver_id": str(prawnik.id), "unlock_mode": "sequential"},
        ]

    def test_the_new_acceptance_gets_the_chosen_steps_not_the_default_one(
        self, workspace, project, create_user, approval_type
    ):
        technolog = _person(workspace, project, "technolog@acceptance.test")
        prawnik = _person(workspace, project, "prawnik@acceptance.test")
        group = _group(workspace, "Technolodzy", technolog)

        response = _client(create_user).post(
            f"/api/workspaces/{workspace.slug}/projects/{project.id}/issues/",
            {
                "name": "Etykieta",
                "type_id": str(approval_type.id),
                "approval_workflow": self._entries(group, technolog, prawnik),
            },
            format="json",
        )

        assert response.status_code == status.HTTP_201_CREATED, response.data
        steps = list(ApprovalStep.objects.filter(approval__issue_id=response.data["id"]).order_by("sort_order"))
        assert [step.name for step in steps] == ["Technolog", "Prawne"]
        assert [step.approver_id for step in steps] == [technolog.id, prawnik.id]
        assert steps[0].issue.target_date == timezone.localdate() + datetime.timedelta(days=3)
        assert steps[1].issue.target_date is None

    def test_an_approver_outside_the_group_of_the_step_is_refused(self, workspace, project, create_user, approval_type):
        technolog = _person(workspace, project, "technolog@acceptance.test")
        prawnik = _person(workspace, project, "prawnik@acceptance.test")
        group = _group(workspace, "Technolodzy", technolog)
        entries = self._entries(group, prawnik, prawnik)

        response = _client(create_user).post(
            f"/api/workspaces/{workspace.slug}/projects/{project.id}/issues/",
            {"name": "Etykieta", "type_id": str(approval_type.id), "approval_workflow": entries},
            format="json",
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert not ApprovalStep.objects.filter(name="Technolog").exists()

    def test_a_workflow_is_only_for_an_acceptance(self, workspace, project, create_user):
        response = _client(create_user).post(
            f"/api/workspaces/{workspace.slug}/projects/{project.id}/issues/",
            {"name": "Zadanie", "approval_workflow": [{"key": "a", "name": "A", "approver_id": str(create_user.id)}]},
            format="json",
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST
