# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""
The acceptance of a work item of kind approval (C1) through its endpoints: the workflow, versions, approvals,
requests for corrections and history, who may do what, the work item hooks, the focus list and project copies.
The rules themselves are pinned by ``tests/unit/utils/test_approval_engine.py``; here they are followed through the
database, on the README worked example.
"""

from unittest import mock

import pytest
from django.core.cache import cache
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from plane.bgtasks.project_copy_task import copy_project_work_items
from plane.db.models import (
    Approval,
    ApprovalDecision,
    ApprovalStep,
    ApprovalVersion,
    Document,
    DocumentAnnotation,
    DocumentAnnotationKind,
    DocumentVersion,
    Issue,
    IssueAssignee,
    IssueTypeKind,
    Project,
    ProjectCopyJob,
    ProjectIssueType,
    ProjectMember,
    State,
    User,
    WorkspaceMember,
)
from plane.utils.approval.hooks import REVIEW_CREATED_BY_WORKFLOW_CODE, STATE_SYSTEM_MANAGED_CODE
from plane.utils.approval.service import ensure_approval
from plane.utils.project_issue_types import ensure_project_kind_type

ADMIN, MEMBER, GUEST = 20, 15, 5


@pytest.fixture(autouse=True)
def _no_broker(db):
    # Removing a step soft-deletes it and its sub-item, which queues the related-object clean-up
    with mock.patch("plane.db.mixins.soft_delete_related_objects.delay"):
        yield


# --- Setup ---------------------------------------------------------------------------------------------------------


def _person(workspace, project, email, role=MEMBER):
    user = User.objects.create(email=email, username=email)
    WorkspaceMember.objects.create(workspace=workspace, member=user, role=role)
    ProjectMember.objects.create(project=project, member=user, role=role, workspace=workspace, is_active=True)
    return user


def _client(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def _project(workspace, user, name="Packaging", identifier="ACC"):
    project = Project.objects.create(
        name=name, identifier=identifier, workspace=workspace, created_by=user, is_issue_type_enabled=True
    )
    ProjectMember.objects.create(project=project, member=user, workspace=workspace, role=ADMIN, is_active=True)
    for group, state_name in (
        ("backlog", "Backlog"),
        ("unstarted", "Todo"),
        ("started", "Doing"),
        ("completed", "Done"),
        ("cancelled", "Dropped"),
    ):
        State.objects.create(
            name=state_name,
            group=group,
            color="#fff",
            project=project,
            workspace=workspace,
            default=group == "unstarted",
        )
    return project


@pytest.fixture
def project(workspace, create_user):
    return _project(workspace, create_user)


@pytest.fixture
def people(workspace, project):
    """The owner of the acceptance, the four approvers of the worked example, a bystander and a guest."""
    return {
        name: _person(workspace, project, f"{name}@acceptance.test", GUEST if name == "guest" else MEMBER)
        for name in ("owner", "anna", "bartek", "celina", "darek", "bystander", "guest")
    }


@pytest.fixture
def approval_type(project):
    return ensure_project_kind_type(project, IssueTypeKind.APPROVAL)


def _state(project, group):
    return State.objects.get(project=project, group=group)


def _acceptance(project, approval_type, owner, name="Label artwork"):
    issue = Issue.objects.create(
        name=name, project=project, workspace=project.workspace, type=approval_type, state=_state(project, "unstarted")
    )
    IssueAssignee.objects.create(issue=issue, assignee=owner, project=project, workspace=project.workspace)
    ensure_approval(issue, owner)
    return issue


@pytest.fixture
def acceptance(project, approval_type, people):
    return _acceptance(project, approval_type, people["owner"])


def _url(issue, tail=""):
    return f"/api/workspaces/{issue.workspace.slug}/projects/{issue.project_id}/issues/{issue.id}/approval/{tail}"


def _document_version(issue, number, user, document=None):
    if document is None:
        document = Document.objects.create(
            project=issue.project, issue=issue, name="Label.pdf", mime_type="application/pdf", provider="native"
        )
    return DocumentVersion.objects.create(
        project=issue.project,
        document=document,
        number=number,
        mime_type="application/pdf",
        size=1024,
        uploaded_by=user,
        uploaded_at=timezone.now(),
    )


def _worked_example(people, restart=True):
    """README: Treść from the start; Prawne and Brand need Treść; Prepress needs both; Właściciel always."""
    return [
        {
            "key": "tresc",
            "name": "Treść",
            "approver_id": str(people["anna"].id),
            "unlock_mode": "custom",
            "restart_on_new_version": restart,
        },
        {
            "key": "prawne",
            "name": "Prawne",
            "approver_id": str(people["bartek"].id),
            "unlock_mode": "custom",
            "depends_on": ["tresc"],
            "restart_on_new_version": restart,
        },
        {
            "key": "brand",
            "name": "Brand",
            "approver_id": str(people["celina"].id),
            "unlock_mode": "custom",
            "depends_on": ["tresc"],
            "restart_on_new_version": restart,
        },
        {
            "key": "prepress",
            "name": "Prepress",
            "approver_id": str(people["darek"].id),
            "unlock_mode": "custom",
            "depends_on": ["prawne", "brand"],
            "restart_on_new_version": restart,
        },
        {
            "key": "wlasciciel",
            "name": "Właściciel",
            "approver_id": str(people["owner"].id),
            "unlock_mode": "always",
            "restart_on_new_version": restart,
        },
    ]


def _put_workflow(client, issue, steps):
    return client.put(_url(issue, "workflow/"), {"steps": steps}, format="json")


def _set_worked_example(issue, people, restart=True):
    response = _put_workflow(_client(people["owner"]), issue, _worked_example(people, restart))
    assert response.status_code == status.HTTP_200_OK, response.data
    return response.data


def _add_version(issue, people, number):
    version = _document_version(issue, number, people["owner"], document=Document.objects.filter(issue=issue).first())
    response = _client(people["owner"]).post(
        _url(issue, "versions/"), {"document_version_id": str(version.id)}, format="json"
    )
    assert response.status_code == status.HTTP_201_CREATED, response.data
    return response.data


def _steps(data):
    """{step name: step} of an acceptance answer."""
    return {step["name"]: step for step in data["steps"]}


def _available(data):
    names = {step["id"]: step["name"] for step in data["steps"]}
    return sorted(names[step_id] for step_id in data["available_step_ids"])


def _approve(issue, people, data, name, who=None):
    step = _steps(data)[name]
    approver = who or next(user for user in people.values() if str(user.id) == step["approver_id"])
    return _client(approver).post(_url(issue, f"steps/{step['id']}/approve/"), {}, format="json")


def _approve_ok(issue, people, data, *names):
    for name in names:
        response = _approve(issue, people, data, name)
        assert response.status_code == status.HTTP_200_OK, (name, response.data)
        data = response.data
    return data


def _read(issue, user):
    response = _client(user).get(_url(issue))
    assert response.status_code == status.HTTP_200_OK, response.data
    return response.data


def _group(issue_id):
    return Issue.all_objects.select_related("state").get(pk=issue_id).state.group


# --- Creation hooks ------------------------------------------------------------------------------------------------


@pytest.mark.contract
@pytest.mark.django_db
class TestCreation:
    def test_creating_an_approval_work_item_in_the_app_creates_its_acceptance_with_one_step(
        self, session_client, workspace, project, approval_type, people
    ):
        response = session_client.post(
            f"/api/workspaces/{workspace.slug}/projects/{project.id}/issues/",
            {"name": "Label artwork", "type_id": str(approval_type.id), "assignee_ids": [str(people["owner"].id)]},
            format="json",
        )
        assert response.status_code == status.HTTP_201_CREATED, response.data

        issue = Issue.objects.get(project=project, name="Label artwork")
        approval = Approval.objects.get(issue=issue)
        assert approval.status == "preparation"
        step = ApprovalStep.objects.get(approval=approval)
        # the first assignee approves the default step, sequential, restarted by a new version
        assert step.approver_id == people["owner"].id
        assert step.unlock_mode == "sequential" and step.restart_on_new_version is True
        assert step.name in ("Approval", "Akceptacja projektu")
        sub_item = step.issue
        assert sub_item.parent_id == issue.id
        assert sub_item.type.kind == IssueTypeKind.REVIEW
        assert IssueAssignee.objects.filter(issue=sub_item, assignee=people["owner"]).exists()
        # no version yet: everything waits
        assert _group(issue.id) == "unstarted" and _group(sub_item.id) == "unstarted"
        assert ProjectIssueType.objects.filter(project=project, issue_type=sub_item.type).exists()

    def test_creating_an_approval_work_item_through_the_public_api_creates_its_acceptance(
        self, api_key_client, create_user, workspace, project, approval_type
    ):
        response = api_key_client.post(
            f"/api/v1/workspaces/{workspace.slug}/projects/{project.id}/issues/",
            {"name": "Carton artwork", "type_id": str(approval_type.id)},
            format="json",
        )
        assert response.status_code == status.HTTP_201_CREATED, response.data

        issue = Issue.objects.get(project=project, name="Carton artwork")
        step = ApprovalStep.objects.get(approval__issue=issue)
        # without assignees, the person who creates it approves the default step
        assert step.approver_id == create_user.id
        assert step.issue.parent_id == issue.id

    def test_other_work_items_get_no_acceptance(self, session_client, workspace, project):
        response = session_client.post(
            f"/api/workspaces/{workspace.slug}/projects/{project.id}/issues/", {"name": "Task"}, format="json"
        )
        assert response.status_code == status.HTTP_201_CREATED, response.data
        assert not Approval.objects.exists()

    def test_adding_a_step_creates_its_sub_item_and_step(self, acceptance, people):
        data = _read(acceptance, people["owner"])
        steps = [{"id": step["id"], "name": step["name"], "approver_id": step["approver_id"]} for step in data["steps"]]
        steps.append(
            {
                "name": "Legal",
                "approver_id": str(people["bartek"].id),
                "due_date": "2026-12-15",
                "unlock_mode": "always",
            }
        )

        response = _put_workflow(_client(people["owner"]), acceptance, steps)

        assert response.status_code == status.HTTP_200_OK, response.data
        assert response.data["changed"] is True and response.data["reset"] is False
        legal = ApprovalStep.objects.get(approval__issue=acceptance, name="Legal")
        assert legal.approver_id == people["bartek"].id
        assert legal.unlock_mode == "always"
        assert legal.issue.parent_id == acceptance.id
        assert legal.issue.type.kind == IssueTypeKind.REVIEW
        assert str(legal.issue.target_date) == "2026-12-15"
        assert IssueAssignee.objects.filter(issue=legal.issue, assignee=people["bartek"]).exists()
        assert [step["name"] for step in response.data["steps"]][-1] == "Legal"

    def test_removing_a_step_removes_its_sub_item(self, acceptance, people):
        data = _set_worked_example(acceptance, people)
        default = ApprovalStep.all_objects.filter(approval__issue=acceptance).exclude(
            id__in=[step["id"] for step in data["steps"]]
        )
        assert default.count() == 1
        assert Issue.all_objects.get(pk=default.get().issue_id).deleted_at is not None
        assert len(data["steps"]) == 5


# --- Refusals on work items ----------------------------------------------------------------------------------------


@pytest.mark.contract
@pytest.mark.django_db
class TestSystemManagedWorkItems:
    def test_a_review_work_item_cannot_be_created_by_hand(self, session_client, workspace, project, acceptance):
        review_type = ensure_project_kind_type(project, IssueTypeKind.REVIEW)
        response = session_client.post(
            f"/api/workspaces/{workspace.slug}/projects/{project.id}/issues/",
            {"name": "Step", "type_id": str(review_type.id), "parent_id": str(acceptance.id)},
            format="json",
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST, response.data
        assert response.data["error_code"] == REVIEW_CREATED_BY_WORKFLOW_CODE
        assert not Issue.objects.filter(project=project, name="Step").exists()

    def test_nor_through_the_public_api(self, api_key_client, workspace, project, acceptance):
        review_type = ensure_project_kind_type(project, IssueTypeKind.REVIEW)
        response = api_key_client.post(
            f"/api/v1/workspaces/{workspace.slug}/projects/{project.id}/issues/",
            {"name": "Step", "type_id": str(review_type.id), "parent": str(acceptance.id)},
            format="json",
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST, response.data
        assert response.data["error_code"] == REVIEW_CREATED_BY_WORKFLOW_CODE

    def test_the_state_of_an_acceptance_and_of_its_steps_cannot_be_set_by_hand(
        self, session_client, workspace, project, acceptance
    ):
        done = _state(project, "completed")
        sub_item = ApprovalStep.objects.get(approval__issue=acceptance).issue
        for issue in (acceptance, sub_item):
            response = session_client.patch(
                f"/api/workspaces/{workspace.slug}/projects/{project.id}/issues/{issue.id}/",
                {"state_id": str(done.id)},
                format="json",
            )
            assert response.status_code == status.HTTP_400_BAD_REQUEST, response.data
            assert response.data["error_code"] == STATE_SYSTEM_MANAGED_CODE
            assert _group(issue.id) == "unstarted"

    def test_sending_the_same_state_or_other_fields_is_fine(self, session_client, workspace, project, acceptance):
        response = session_client.patch(
            f"/api/workspaces/{workspace.slug}/projects/{project.id}/issues/{acceptance.id}/",
            {"state_id": str(_state(project, "unstarted").id), "priority": "high"},
            format="json",
        )
        assert response.status_code == status.HTTP_204_NO_CONTENT, response.data

    def test_the_public_api_refuses_the_state_too(self, api_key_client, workspace, project, acceptance):
        response = api_key_client.patch(
            f"/api/v1/workspaces/{workspace.slug}/projects/{project.id}/issues/{acceptance.id}/",
            {"state": str(_state(project, "completed").id)},
            format="json",
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST, response.data
        assert response.data["error_code"] == STATE_SYSTEM_MANAGED_CODE
        assert _group(acceptance.id) == "unstarted"

    def test_the_state_of_other_work_items_can_still_be_set(self, session_client, workspace, project):
        task = Issue.objects.create(
            name="Task", project=project, workspace=workspace, state=_state(project, "unstarted")
        )
        response = session_client.patch(
            f"/api/workspaces/{workspace.slug}/projects/{project.id}/issues/{task.id}/",
            {"state_id": str(_state(project, "started").id)},
            format="json",
        )
        assert response.status_code == status.HTTP_204_NO_CONTENT, response.data


# --- Reading and permissions ---------------------------------------------------------------------------------------


@pytest.mark.contract
@pytest.mark.django_db
class TestReadAndPermissions:
    def test_the_acceptance_with_its_steps_and_what_the_caller_may_do(self, acceptance, people):
        data = _read(acceptance, people["owner"])
        assert data["issue_id"] == str(acceptance.id)
        assert data["status"] == "preparation"
        assert data["current_version"] is None and data["latest_version"] is None
        assert len(data["steps"]) == 1
        step = data["steps"][0]
        assert step["approver_id"] == str(people["owner"].id)
        assert step["status"] == "locked"
        assert data["available_step_ids"] == []
        assert data["can_configure"] is True
        assert data["can_request_corrections"] is False

    def test_a_member_reads_but_does_not_configure(self, acceptance, people):
        data = _read(acceptance, people["bystander"])
        assert data["can_configure"] is False

    def test_the_workflow_reads_the_same(self, acceptance, people):
        response = _client(people["bystander"]).get(_url(acceptance, "workflow/"))
        assert response.status_code == status.HTTP_200_OK, response.data
        assert response.data["steps"] == _read(acceptance, people["bystander"])["steps"]

    def test_a_work_item_that_is_not_an_acceptance_answers_404(self, project, people):
        task = Issue.objects.create(
            name="Task", project=project, workspace=project.workspace, state=_state(project, "unstarted")
        )
        response = _client(people["owner"]).get(_url(task))
        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert response.data["error_code"] == "not_an_approval"

    def test_an_acceptance_without_its_record_gets_it_on_first_read(self, project, approval_type, people):
        # made by a path without the creation hook (an import)
        issue = Issue.objects.create(
            name="Imported",
            project=project,
            workspace=project.workspace,
            type=approval_type,
            state=_state(project, "unstarted"),
        )
        data = _read(issue, people["owner"])
        assert len(data["steps"]) == 1
        assert Approval.objects.filter(issue=issue).exists()

    def test_someone_outside_the_project_is_refused(self, workspace, acceptance):
        stranger = User.objects.create(email="stranger@acceptance.test", username="stranger")
        WorkspaceMember.objects.create(workspace=workspace, member=stranger, role=MEMBER)
        response = _client(stranger).get(_url(acceptance))
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_a_guest_who_takes_no_part_cannot_see_the_acceptance(self, acceptance, people):
        response = _client(people["guest"]).get(_url(acceptance))
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_a_project_admin_configures_without_being_an_owner(self, session_client, acceptance, people):
        response = _put_workflow(session_client, acceptance, _worked_example(people))
        assert response.status_code == status.HTTP_200_OK, response.data
        assert len(response.data["steps"]) == 5

    def test_a_member_who_is_not_an_owner_cannot_configure_or_upload(self, acceptance, people):
        client = _client(people["bystander"])
        refused = _put_workflow(client, acceptance, _worked_example(people))
        assert refused.status_code == status.HTTP_403_FORBIDDEN
        assert refused.data["error_code"] == "not_allowed"
        version = _document_version(acceptance, 1, people["owner"])
        upload = client.post(_url(acceptance, "versions/"), {"document_version_id": str(version.id)}, format="json")
        assert upload.status_code == status.HTTP_403_FORBIDDEN
        assert not acceptance.approval.versions.exists()

    def test_an_owner_through_a_group_configures(self, workspace, project, approval_type, people):
        from plane.db.models import GroupKind, IssueGroupAssignee, UserGroup, UserGroupMember

        issue = _acceptance(project, approval_type, people["owner"], name="Group owned")
        group = UserGroup.objects.create(workspace=workspace, name="Marketing", kind=GroupKind.GROUP)
        UserGroupMember.objects.create(group=group, user=people["bystander"], workspace=workspace)
        IssueGroupAssignee.objects.create(issue=issue, group=group, project=project, workspace=workspace)
        assert _read(issue, people["bystander"])["can_configure"] is True

    def test_guests_can_be_approvers_and_see_and_approve_their_step(self, acceptance, people):
        steps = [{"name": "Guest review", "approver_id": str(people["guest"].id)}]
        assert _put_workflow(_client(people["owner"]), acceptance, steps).status_code == status.HTTP_200_OK
        _add_version(acceptance, people, 1)

        data = _read(acceptance, people["guest"])
        assert data["my_available_step_ids"] == [data["steps"][0]["id"]]
        approved = _approve(acceptance, people, data, "Guest review")
        assert approved.status_code == status.HTTP_200_OK, approved.data
        assert approved.data["status"] == "approved"

    def test_an_approver_must_be_a_member_or_guest_of_the_project(self, workspace, acceptance, people):
        outsider = User.objects.create(email="outsider@acceptance.test", username="outsider")
        WorkspaceMember.objects.create(workspace=workspace, member=outsider, role=MEMBER)
        response = _put_workflow(
            _client(people["owner"]), acceptance, [{"name": "Outside", "approver_id": str(outsider.id)}]
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data["error_code"] == "invalid_approver"


# --- Workflow validation -------------------------------------------------------------------------------------------


@pytest.mark.contract
@pytest.mark.django_db
class TestWorkflowValidation:
    def _refused(self, acceptance, people, steps, code):
        before = list(ApprovalStep.objects.filter(approval__issue=acceptance).values_list("id", flat=True))
        response = _put_workflow(_client(people["owner"]), acceptance, steps)
        assert response.status_code == status.HTTP_400_BAD_REQUEST, response.data
        assert response.data["error_code"] == code
        # nothing changed
        assert list(ApprovalStep.objects.filter(approval__issue=acceptance).values_list("id", flat=True)) == before

    def test_a_cycle_is_refused(self, acceptance, people):
        anna = str(people["anna"].id)
        steps = [
            {"key": "a", "name": "A", "approver_id": anna, "unlock_mode": "custom", "depends_on": ["b"]},
            {"key": "b", "name": "B", "approver_id": anna, "unlock_mode": "custom", "depends_on": ["a"]},
        ]
        self._refused(acceptance, people, steps, "cycle")

    def test_a_missing_prerequisite_is_refused(self, acceptance, people):
        steps = [
            {
                "name": "A",
                "approver_id": str(people["anna"].id),
                "unlock_mode": "custom",
                "depends_on": ["00000000-0000-4000-8000-000000000000"],
            }
        ]
        self._refused(acceptance, people, steps, "missing_dependency")

    def test_a_step_cannot_wait_for_itself(self, acceptance, people):
        steps = [
            {
                "key": "a",
                "name": "A",
                "approver_id": str(people["anna"].id),
                "unlock_mode": "custom",
                "depends_on": ["a"],
            }
        ]
        self._refused(acceptance, people, steps, "self_dependency")

    def test_a_step_others_wait_for_cannot_be_removed_alone(self, acceptance, people):
        data = _set_worked_example(acceptance, people)
        by_name = _steps(data)
        kept = [
            {
                "id": step["id"],
                "name": step["name"],
                "approver_id": step["approver_id"],
                "unlock_mode": step["unlock_mode"],
                "depends_on": step["depends_on"],
            }
            for name, step in by_name.items()
            if name != "Treść"
        ]
        self._refused(acceptance, people, kept, "missing_dependency")

    def test_at_least_one_step_must_remain(self, acceptance, people):
        self._refused(acceptance, people, [], "empty_workflow")

    def test_the_steps_must_be_a_list(self, acceptance, people):
        response = _client(people["owner"]).put(_url(acceptance, "workflow/"), {}, format="json")
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data["error_code"] == "invalid_workflow"

    def test_an_unknown_unlock_mode_and_a_bad_date_are_refused(self, acceptance, people):
        anna = str(people["anna"].id)
        self._refused(
            acceptance, people, [{"name": "A", "approver_id": anna, "unlock_mode": "never"}], "invalid_unlock_mode"
        )
        self._refused(acceptance, people, [{"name": "A", "approver_id": anna, "due_date": "soon"}], "invalid_due_date")

    def test_a_step_needs_a_name_and_an_approver(self, acceptance, people):
        self._refused(acceptance, people, [{"name": " ", "approver_id": str(people["anna"].id)}], "name_required")
        self._refused(acceptance, people, [{"name": "A", "approver_id": None}], "approver_required")


# --- Versions, approvals, corrections ------------------------------------------------------------------------------


@pytest.mark.contract
@pytest.mark.django_db
class TestWorkedExample:
    def test_the_worked_example_through_the_endpoints(self, acceptance, people):
        data = _set_worked_example(acceptance, people)
        assert data["status"] == "preparation"
        assert {step["status"] for step in data["steps"]} == {"locked"}
        by_name = _steps(data)
        assert by_name["Prepress"]["depends_on"] == sorted([by_name["Prawne"]["id"], by_name["Brand"]["id"]])

        version = _add_version(acceptance, people, 1)
        assert version["number"] == 1 and version["decisions"] == []
        data = _read(acceptance, people["owner"])
        assert data["status"] == "in_approval"
        assert _available(data) == ["Treść", "Właściciel"]
        assert _group(acceptance.id) == "started"
        assert _group(_steps(data)["Treść"]["issue_id"]) == "started"
        assert _group(_steps(data)["Prepress"]["issue_id"]) == "unstarted"

        # Prepress waits for Prawne and Brand
        early = _approve(acceptance, people, data, "Prepress")
        assert early.status_code == status.HTTP_409_CONFLICT
        assert early.data["error_code"] == "step_not_available"

        data = _approve_ok(acceptance, people, data, "Treść")
        assert _available(data) == ["Brand", "Prawne", "Właściciel"]
        data = _approve_ok(acceptance, people, data, "Brand", "Prawne")
        assert _available(data) == ["Prepress", "Właściciel"]
        data = _approve_ok(acceptance, people, data, "Prepress")
        assert data["status"] == "in_approval", "the always-available step is still required"
        data = _approve_ok(acceptance, people, data, "Właściciel")

        assert data["status"] == "approved"
        assert {step["status"] for step in data["steps"]} == {"approved"}
        assert _group(acceptance.id) == "completed"
        assert {_group(step["issue_id"]) for step in data["steps"]} == {"completed"}
        assert data["latest_version"]["approved_by"] == str(people["owner"].id)
        decision = _steps(data)["Treść"]["decision"]
        assert decision["decided_by"] == str(people["anna"].id) and decision["carried"] is False

    def test_only_the_approver_of_a_step_approves_it(self, acceptance, people):
        data = _set_worked_example(acceptance, people)
        _add_version(acceptance, people, 1)
        for who in ("owner", "bartek", "bystander"):
            response = _approve(acceptance, people, data, "Treść", who=people[who])
            assert response.status_code == status.HTTP_403_FORBIDDEN, who
            assert response.data["error_code"] == "not_approver"
        assert not ApprovalDecision.objects.exists()

    def test_approving_before_any_version_is_refused(self, acceptance, people):
        data = _read(acceptance, people["owner"])
        response = _approve(acceptance, people, data, data["steps"][0]["name"])
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data["error_code"] == "no_version"

    def test_approvals_are_given_on_the_latest_version_only(self, acceptance, people):
        data = _set_worked_example(acceptance, people)
        _add_version(acceptance, people, 1)
        _add_version(acceptance, people, 2)
        step = _steps(data)["Treść"]
        response = _client(people["anna"]).post(
            _url(acceptance, f"steps/{step['id']}/approve/"), {"version": 1}, format="json"
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data["error_code"] == "not_latest_version"
        ok = _client(people["anna"]).post(
            _url(acceptance, f"steps/{step['id']}/approve/"), {"version": 2}, format="json"
        )
        assert ok.status_code == status.HTTP_200_OK, ok.data

    def test_a_step_of_another_acceptance_is_not_found(self, project, approval_type, acceptance, people):
        other = _acceptance(project, approval_type, people["owner"], name="Other")
        step = ApprovalStep.objects.get(approval__issue=other)
        response = _client(people["owner"]).post(_url(acceptance, f"steps/{step.id}/approve/"), {}, format="json")
        assert response.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.contract
@pytest.mark.django_db
class TestVersions:
    def test_versions_are_listed_and_read_one_by_one(self, acceptance, people):
        data = _set_worked_example(acceptance, people)
        _add_version(acceptance, people, 1)
        _approve_ok(acceptance, people, data, "Treść")
        _add_version(acceptance, people, 2)

        listed = _client(people["bystander"]).get(_url(acceptance, "versions/"))
        assert listed.status_code == status.HTTP_200_OK
        assert [(v["number"], v["is_latest"]) for v in listed.data] == [(1, False), (2, True)]
        assert listed.data[0]["decision_count"] == 1 and listed.data[0]["step_count"] == 5

        one = _client(people["bystander"]).get(_url(acceptance, "versions/1/"))
        assert one.status_code == status.HTTP_200_OK
        assert one.data["number"] == 1
        assert [step["name"] for step in one.data["workflow"]] == [
            "Treść",
            "Prawne",
            "Brand",
            "Prepress",
            "Właściciel",
        ]
        assert [d["step_id"] for d in one.data["decisions"]] == [_steps(data)["Treść"]["id"]]
        assert one.data["correction_requests"] == []
        assert one.data["document_version_number"] == 1

        missing = _client(people["bystander"]).get(_url(acceptance, "versions/9/"))
        assert missing.status_code == status.HTTP_404_NOT_FOUND

    def test_a_version_must_be_of_this_work_item_the_same_document_and_newer(
        self, project, approval_type, acceptance, people
    ):
        owner = _client(people["owner"])
        other = _acceptance(project, approval_type, people["owner"], name="Other")
        foreign = _document_version(other, 1, people["owner"])
        response = owner.post(_url(acceptance, "versions/"), {"document_version_id": str(foreign.id)}, format="json")
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data["error_code"] == "other_work_item"

        first = _document_version(acceptance, 2, people["owner"])
        assert (
            owner.post(_url(acceptance, "versions/"), {"document_version_id": str(first.id)}, format="json").status_code
            == status.HTTP_201_CREATED
        )

        second_document = _document_version(acceptance, 3, people["owner"])
        response = owner.post(
            _url(acceptance, "versions/"), {"document_version_id": str(second_document.id)}, format="json"
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data["error_code"] == "other_document"

        older = _document_version(acceptance, 1, people["owner"], document=first.document)
        response = owner.post(_url(acceptance, "versions/"), {"document_version_id": str(older.id)}, format="json")
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data["error_code"] == "version_not_newer"

    def test_an_unknown_document_version_answers_404(self, acceptance, people):
        response = _client(people["owner"]).post(
            _url(acceptance, "versions/"),
            {"document_version_id": "00000000-0000-4000-8000-000000000000"},
            format="json",
        )
        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert response.data["error_code"] == "document_version_missing"

    def test_a_corrupted_version_is_refused(self, acceptance, people):
        version = _document_version(acceptance, 1, people["owner"])
        DocumentVersion.objects.filter(pk=version.pk).update(checksum_status="mismatch")
        response = _client(people["owner"]).post(
            _url(acceptance, "versions/"), {"document_version_id": str(version.id)}, format="json"
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data["error_code"] == "checksum_mismatch"


@pytest.mark.contract
@pytest.mark.django_db
class TestCarryAndReset:
    def test_steps_restart_on_a_new_version_by_default(self, acceptance, people):
        data = _set_worked_example(acceptance, people)
        _add_version(acceptance, people, 1)
        _approve_ok(acceptance, people, data, "Treść", "Właściciel")
        version = _add_version(acceptance, people, 2)
        assert version["decisions"] == []
        assert _available(_read(acceptance, people["owner"])) == ["Treść", "Właściciel"]

    def test_a_step_with_restart_off_keeps_its_approval_on_the_next_version(self, acceptance, people):
        data = _set_worked_example(acceptance, people)
        tresc = _steps(data)["Treść"]
        steps = [
            {
                "id": step["id"],
                "name": step["name"],
                "approver_id": step["approver_id"],
                "unlock_mode": step["unlock_mode"],
                "depends_on": step["depends_on"],
                "restart_on_new_version": step["id"] != tresc["id"],
            }
            for step in data["steps"]
        ]
        changed = _put_workflow(_client(people["owner"]), acceptance, steps)
        assert changed.status_code == status.HTTP_200_OK, changed.data

        _add_version(acceptance, people, 1)
        _approve_ok(acceptance, people, data, "Treść", "Właściciel")
        version = _add_version(acceptance, people, 2)

        assert len(version["decisions"]) == 1
        carried = version["decisions"][0]
        assert carried["step_id"] == tresc["id"]
        assert carried["carried"] is True
        assert carried["source_version"] == 1 and carried["carried_from_version"] == 1
        assert carried["decided_by"] == str(people["anna"].id)
        data = _read(acceptance, people["owner"])
        assert _steps(data)["Treść"]["status"] == "approved"
        assert _available(data) == ["Brand", "Prawne", "Właściciel"]

    def test_when_every_step_is_carried_the_new_version_is_approved_at_once(self, acceptance, people):
        data = _set_worked_example(acceptance, people, restart=False)
        _add_version(acceptance, people, 1)
        _approve_ok(acceptance, people, data, "Treść", "Prawne", "Brand", "Prepress", "Właściciel")
        version = _add_version(acceptance, people, 2)
        assert version["approved_at"] is not None
        assert len(version["decisions"]) == 5
        assert _read(acceptance, people["owner"])["status"] == "approved"

    def test_a_changed_approver_resets_and_nothing_is_carried(self, acceptance, people):
        data = _set_worked_example(acceptance, people, restart=False)
        _add_version(acceptance, people, 1)
        _approve_ok(acceptance, people, data, "Treść")
        steps = [
            {
                "id": step["id"],
                "name": step["name"],
                "approver_id": str(people["bartek"].id) if step["name"] == "Treść" else step["approver_id"],
                "unlock_mode": step["unlock_mode"],
                "depends_on": step["depends_on"],
                "restart_on_new_version": False,
            }
            for step in data["steps"]
        ]
        changed = _put_workflow(_client(people["owner"]), acceptance, steps)
        assert changed.data["reset"] is True
        version = _add_version(acceptance, people, 2)
        assert version["decisions"] == []

    def test_renaming_a_step_resets_the_latest_version(self, acceptance, people):
        data = _set_worked_example(acceptance, people)
        _add_version(acceptance, people, 1)
        _approve_ok(acceptance, people, data, "Treść", "Brand")
        steps = [
            {
                "id": step["id"],
                "name": "Brand book" if step["name"] == "Brand" else step["name"],
                "approver_id": step["approver_id"],
                "unlock_mode": step["unlock_mode"],
                "depends_on": step["depends_on"],
            }
            for step in data["steps"]
        ]

        response = _put_workflow(_client(people["owner"]), acceptance, steps)

        assert response.status_code == status.HTTP_200_OK, response.data
        assert response.data["reset"] is True and response.data["changed"] is True
        assert response.data["latest_version"]["decision_count"] == 0
        assert _available(response.data) == ["Treść", "Właściciel"]
        assert _group(_steps(response.data)["Treść"]["issue_id"]) == "started"
        verbs = [event["verb"] for event in _client(people["owner"]).get(_url(acceptance, "events/")).data]
        assert verbs[:2] == ["approvals_reset", "workflow_changed"]

    def test_a_reset_leaves_older_versions_alone(self, acceptance, people):
        data = _set_worked_example(acceptance, people)
        _add_version(acceptance, people, 1)
        _approve_ok(acceptance, people, data, "Treść")
        _add_version(acceptance, people, 2)
        _approve_ok(acceptance, people, data, "Treść")
        steps = [
            {
                "id": step["id"],
                "name": step["name"],
                "approver_id": step["approver_id"],
                "unlock_mode": "sequential",
                "depends_on": [],
            }
            for step in data["steps"]
        ]
        assert _put_workflow(_client(people["owner"]), acceptance, steps).data["reset"] is True
        old = _client(people["owner"]).get(_url(acceptance, "versions/1/")).data
        assert len(old["decisions"]) == 1
        assert [step["mode"] for step in old["workflow"]] == ["custom", "custom", "custom", "custom", "always"]
        latest = _client(people["owner"]).get(_url(acceptance, "versions/2/")).data
        assert latest["decisions"] == []
        assert {step["mode"] for step in latest["workflow"]} == {"sequential"}

    def test_due_dates_and_restart_switches_keep_the_decisions(self, acceptance, people):
        data = _set_worked_example(acceptance, people)
        _add_version(acceptance, people, 1)
        _approve_ok(acceptance, people, data, "Treść")
        steps = [
            {
                "id": step["id"],
                "name": step["name"],
                "approver_id": step["approver_id"],
                "unlock_mode": step["unlock_mode"],
                "depends_on": step["depends_on"],
                "due_date": "2027-01-15",
                "restart_on_new_version": False,
            }
            for step in data["steps"]
        ]

        response = _put_workflow(_client(people["owner"]), acceptance, steps)

        assert response.status_code == status.HTTP_200_OK, response.data
        assert response.data["reset"] is False and response.data["changed"] is True
        assert response.data["latest_version"]["decision_count"] == 1
        assert _steps(response.data)["Treść"]["status"] == "approved"
        assert {str(step["due_date"]) for step in response.data["steps"]} == {"2027-01-15"}


@pytest.mark.contract
@pytest.mark.django_db
class TestCorrections:
    def _comment(self, acceptance, user, comment="Fix the barcode"):
        return _client(user).post(_url(acceptance, "request-corrections/"), {"comment": comment}, format="json")

    def test_corrections_pause_every_approval_until_a_new_version(self, acceptance, people):
        data = _set_worked_example(acceptance, people)
        _add_version(acceptance, people, 1)
        data = _approve_ok(acceptance, people, data, "Treść")

        response = self._comment(acceptance, people["owner"])

        assert response.status_code == status.HTTP_200_OK, response.data
        data = response.data
        assert data["status"] == "corrections_requested"
        assert data["available_step_ids"] == []
        assert _steps(data)["Właściciel"]["status"] == "paused"
        assert _steps(data)["Treść"]["status"] == "approved"
        assert _group(_steps(data)["Właściciel"]["issue_id"]) == "unstarted"
        assert data["can_request_corrections"] is False
        blocked = _approve(acceptance, people, data, "Właściciel")
        assert blocked.status_code == status.HTTP_409_CONFLICT
        assert blocked.data["error_code"] == "review_blocked"
        again = self._comment(acceptance, people["owner"])
        assert again.status_code == status.HTTP_409_CONFLICT
        assert again.data["error_code"] == "review_blocked"

        detail = _client(people["owner"]).get(_url(acceptance, "versions/1/")).data
        assert detail["review_blocked"] is True
        assert [c["comment"] for c in detail["correction_requests"]] == ["Fix the barcode"]

        _add_version(acceptance, people, 2)
        data = _read(acceptance, people["owner"])
        assert data["status"] == "in_approval"
        assert _available(data) == ["Treść", "Właściciel"]

    def test_a_comment_is_needed(self, acceptance, people):
        _add_version(acceptance, people, 1)
        response = self._comment(acceptance, people["owner"], comment="  ")
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data["error_code"] == "comment_required"
        too_long = self._comment(acceptance, people["owner"], comment="x" * 2001)
        assert too_long.data["error_code"] == "comment_too_long"

    def test_an_open_annotation_on_the_version_replaces_the_comment(self, acceptance, people):
        _add_version(acceptance, people, 1)
        document_version = ApprovalVersion.objects.get(approval__issue=acceptance, number=1).document_version
        remark = DocumentAnnotation.objects.create(
            document_version=document_version,
            page=1,
            kind=DocumentAnnotationKind.PAGE,
            body="The barcode is cut off",
            author=people["anna"],
            project=acceptance.project,
            workspace=acceptance.workspace,
        )
        # A remark that is resolved no longer counts
        remark.resolved_at = timezone.now()
        remark.resolved_by = people["anna"]
        remark.save()
        refused = self._comment(acceptance, people["owner"], comment="")
        assert refused.status_code == status.HTTP_400_BAD_REQUEST
        assert refused.data["error_code"] == "comment_required"

        remark.resolved_at = None
        remark.resolved_by = None
        remark.save()
        response = self._comment(acceptance, people["owner"], comment="")

        assert response.status_code == status.HTTP_200_OK, response.data
        assert response.data["status"] == "corrections_requested"

    def test_not_before_the_first_version(self, acceptance, people):
        response = self._comment(acceptance, people["owner"])
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data["error_code"] == "no_version"

    def test_the_approver_of_an_available_step_may_others_may_not(self, acceptance, people):
        _set_worked_example(acceptance, people)
        _add_version(acceptance, people, 1)
        for who in ("darek", "bystander"):
            response = self._comment(acceptance, people[who])
            assert response.status_code == status.HTTP_403_FORBIDDEN, who
            assert response.data["error_code"] == "not_allowed"
        assert _read(acceptance, people["darek"])["can_request_corrections"] is False
        assert _read(acceptance, people["anna"])["can_request_corrections"] is True
        assert self._comment(acceptance, people["anna"]).status_code == status.HTTP_200_OK

    def test_a_decision_given_before_corrections_is_carried_when_the_step_does_not_restart(self, acceptance, people):
        data = _set_worked_example(acceptance, people, restart=False)
        _add_version(acceptance, people, 1)
        _approve_ok(acceptance, people, data, "Treść")
        assert self._comment(acceptance, people["owner"]).status_code == status.HTTP_200_OK
        version = _add_version(acceptance, people, 2)
        assert [d["step_id"] for d in version["decisions"]] == [_steps(data)["Treść"]["id"]]


@pytest.mark.contract
@pytest.mark.django_db
class TestEvents:
    def test_the_history_newest_first(self, acceptance, people):
        data = _set_worked_example(acceptance, people)
        _add_version(acceptance, people, 1)
        _approve_ok(acceptance, people, data, "Treść")
        _client(people["owner"]).post(_url(acceptance, "request-corrections/"), {"comment": "Fix"}, format="json")

        response = _client(people["bystander"]).get(_url(acceptance, "events/"))

        assert response.status_code == status.HTTP_200_OK
        assert [event["verb"] for event in response.data] == [
            "corrections_requested",
            "step_approved",
            "version_added",
            "workflow_changed",
            "created",
        ]
        approved = response.data[1]
        assert approved["actor"] == str(people["anna"].id)
        assert approved["version"] == 1
        assert approved["payload"]["step_name"] == "Treść"
        assert response.data[0]["payload"]["comment"] == "Fix"


# --- Focus ---------------------------------------------------------------------------------------------------------


@pytest.mark.contract
@pytest.mark.django_db
class TestFocus:
    def _to_approve(self, workspace, user):
        response = _client(user).get(f"/api/workspaces/{workspace.slug}/focus/")
        assert response.status_code == status.HTTP_200_OK, response.data
        return response.data["to_approve"]

    def test_my_available_steps_are_to_approve_locked_and_approved_ones_are_not(self, workspace, acceptance, people):
        data = _set_worked_example(acceptance, people)
        assert self._to_approve(workspace, people["anna"])["count"] == 0, "nothing before the first version"
        _add_version(acceptance, people, 1)

        mine = self._to_approve(workspace, people["anna"])
        assert mine["count"] == 1
        item = mine["items"][0]
        assert str(item["id"]) == _steps(data)["Treść"]["issue_id"]
        assert item["approval_step"] == {
            "step_id": _steps(data)["Treść"]["id"],
            "approval_issue_id": str(acceptance.id),
            "name": "Treść",
        }
        assert item["approver_department_ids"] == []
        # Prepress is locked
        assert self._to_approve(workspace, people["darek"])["count"] == 0

        _approve_ok(acceptance, people, data, "Treść")
        assert self._to_approve(workspace, people["anna"])["count"] == 0
        assert self._to_approve(workspace, people["bartek"])["count"] == 1

    def test_paused_steps_are_not_to_approve(self, workspace, acceptance, people):
        _set_worked_example(acceptance, people)
        _add_version(acceptance, people, 1)
        _client(people["owner"]).post(_url(acceptance, "request-corrections/"), {"comment": "Fix"}, format="json")
        assert self._to_approve(workspace, people["anna"])["count"] == 0

    def test_a_guest_finds_the_steps_they_approve(self, workspace, acceptance, people):
        steps = [{"name": "Guest review", "approver_id": str(people["guest"].id)}]
        assert _put_workflow(_client(people["owner"]), acceptance, steps).status_code == status.HTTP_200_OK
        _add_version(acceptance, people, 1)
        to_approve = self._to_approve(workspace, people["guest"])
        assert to_approve["count"] == 1
        assert to_approve["items"][0]["approval_step"]["name"] == "Guest review"


# --- Project copies ------------------------------------------------------------------------------------------------


@pytest.mark.contract
@pytest.mark.django_db
class TestProjectCopy:
    @pytest.fixture(autouse=True)
    def _isolate(self):
        cache.clear()
        with mock.patch.object(copy_project_work_items, "delay"):
            yield

    def test_a_copy_keeps_the_type_links_but_not_the_acceptances(
        self, session_client, workspace, project, acceptance, people
    ):
        Issue.objects.create(name="Task", project=project, workspace=workspace, state=_state(project, "unstarted"))
        review_type = ApprovalStep.objects.get(approval__issue=acceptance).issue.type

        response = session_client.post(
            f"/api/workspaces/{workspace.slug}/projects/{project.id}/duplicate/",
            {"include": {"work_items": True}},
            format="json",
        )
        assert response.status_code == status.HTTP_201_CREATED, response.data
        assert response.data["copy_summary"]["work_items"]["total"] == 1
        copy_id = response.data["id"]
        job = ProjectCopyJob.objects.get(target_project_id=copy_id)
        copy_project_work_items(str(job.id))
        job.refresh_from_db()

        assert list(Issue.objects.filter(project_id=copy_id).values_list("name", flat=True)) == ["Task"]
        assert not Approval.objects.filter(project_id=copy_id).exists()
        for issue_type in (acceptance.type, review_type):
            assert ProjectIssueType.objects.filter(project_id=copy_id, issue_type=issue_type).exists()
        assert "work_items:acceptances-not-copied" in job.skipped
