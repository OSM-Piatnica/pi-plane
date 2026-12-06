# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""
The workspace list of acceptances behind the Approvals app (C6): what a person sees, the sections, the stages, the
filters, the order, the pages, who may not see what and how many queries it costs.
"""

import datetime
from unittest import mock

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from plane.db.models import (
    Document,
    DocumentVersion,
    GroupKind,
    Issue,
    IssueAssignee,
    IssueGroupAssignee,
    IssueTypeKind,
    Project,
    ProjectMember,
    State,
    User,
    UserGroup,
    UserGroupMember,
    WorkspaceFeature,
    WorkspaceMember,
)
from plane.utils.approval.service import ensure_approval
from plane.utils.project_issue_types import ensure_project_kind_type

ADMIN, MEMBER, GUEST = 20, 15, 5
TODAY = datetime.datetime.now(datetime.UTC).date()
YESTERDAY = TODAY - datetime.timedelta(days=1)
SOON = TODAY + datetime.timedelta(days=3)
LATER = TODAY + datetime.timedelta(days=30)


@pytest.fixture(autouse=True)
def _no_broker(db):
    # Removing a step soft-deletes it and its sub-item, which queues the related-object clean-up
    with mock.patch("plane.db.mixins.soft_delete_related_objects.delay"):
        yield


def _person(workspace, project, email, role=MEMBER):
    user = User.objects.create(email=email, username=email)
    WorkspaceMember.objects.create(workspace=workspace, member=user, role=role)
    if project is not None:
        ProjectMember.objects.create(project=project, member=user, role=role, workspace=workspace, is_active=True)
    return user


def _client(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def _project(workspace, user, name="Packaging", identifier="ACC", **extra):
    project = Project.objects.create(
        name=name, identifier=identifier, workspace=workspace, created_by=user, is_issue_type_enabled=True, **extra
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
    return {
        name: _person(workspace, project, f"{name}@approvals.test", GUEST if name == "guest" else MEMBER)
        for name in ("owner", "anna", "bartek", "bystander", "guest")
    }


@pytest.fixture
def approvals_on(workspace):
    WorkspaceFeature.objects.create(workspace=workspace, key="approvals", is_enabled=True)


def _url(workspace):
    return f"/api/workspaces/{workspace.slug}/approvals/"


def _list(user, workspace, **params):
    response = _client(user).get(_url(workspace), params)
    assert response.status_code == status.HTTP_200_OK, response.data
    return response.data


def _names(data):
    return [item["name"] for item in data["results"]]


def _acceptance(project, owner, name, created_by=None, **dates):
    approval_type = ensure_project_kind_type(project, IssueTypeKind.APPROVAL)
    issue = Issue.objects.create(
        name=name,
        project=project,
        workspace=project.workspace,
        type=approval_type,
        state=State.objects.get(project=project, group="unstarted"),
        **dates,
    )
    if created_by is not None:
        # BaseModel.save() sets created_by from the request user (none in a test), so it is set afterwards
        Issue.objects.filter(pk=issue.pk).update(created_by=created_by)
    IssueAssignee.objects.create(issue=issue, assignee=owner, project=project, workspace=project.workspace)
    ensure_approval(issue, owner)
    return issue


def _workflow(issue, owner, *approvers):
    """Two sequential steps by default: the first approver, then the second."""
    steps = [{"name": f"Step {index + 1}", "approver_id": str(user.id)} for index, user in enumerate(approvers)]
    response = _client(owner).put(
        f"/api/workspaces/{issue.workspace.slug}/projects/{issue.project_id}/issues/{issue.id}/approval/workflow/",
        {"steps": steps},
        format="json",
    )
    assert response.status_code == status.HTTP_200_OK, response.data


def _add_version(issue, owner, file_name="Label.pdf"):
    document = Document.objects.filter(issue=issue).first()
    if document is None:
        document = Document.objects.create(
            project=issue.project, issue=issue, name=file_name, mime_type="application/pdf", provider="native"
        )
    number = (DocumentVersion.objects.filter(document=document).count()) + 1
    version = DocumentVersion.objects.create(
        project=issue.project,
        document=document,
        number=number,
        mime_type="application/pdf",
        size=1024,
        uploaded_by=owner,
        uploaded_at=timezone.now(),
    )
    response = _client(owner).post(
        f"/api/workspaces/{issue.workspace.slug}/projects/{issue.project_id}/issues/{issue.id}/approval/versions/",
        {"document_version_id": str(version.id)},
        format="json",
    )
    assert response.status_code == status.HTTP_201_CREATED, response.data


def _approve(issue, user, step_name):
    base = f"/api/workspaces/{issue.workspace.slug}/projects/{issue.project_id}/issues/{issue.id}/approval/"
    steps = _client(user).get(base).data["steps"]
    step = next(row for row in steps if row["name"] == step_name)
    response = _client(user).post(f"{base}steps/{step['id']}/approve/", {}, format="json")
    assert response.status_code == status.HTTP_200_OK, response.data


def _corrections(issue, user):
    base = f"/api/workspaces/{issue.workspace.slug}/projects/{issue.project_id}/issues/{issue.id}/approval/"
    response = _client(user).post(f"{base}request-corrections/", {"comment": "Fix the colours"}, format="json")
    assert response.status_code == status.HTTP_200_OK, response.data


@pytest.fixture
def stages(project, people):
    """One acceptance per stage: preparation, in approval (step 1 is anna's), corrections requested and approved."""
    owner, anna, bartek = people["owner"], people["anna"], people["bartek"]
    prep = _acceptance(project, owner, "Prep", target_date=LATER)
    _workflow(prep, owner, anna)

    review = _acceptance(project, owner, "Review", target_date=SOON)
    _workflow(review, owner, anna, bartek)
    _add_version(review, owner, "Review.pdf")

    fixing = _acceptance(project, owner, "Fixing", target_date=YESTERDAY)
    _workflow(fixing, owner, anna)
    _add_version(fixing, owner, "Fixing.pdf")
    _corrections(fixing, owner)

    done = _acceptance(project, owner, "Done", target_date=YESTERDAY)
    _workflow(done, owner, anna)
    _add_version(done, owner, "Done.pdf")
    _approve(done, anna, "Step 1")
    return {"prep": prep, "review": review, "fixing": fixing, "done": done}


@pytest.mark.contract
@pytest.mark.django_db
class TestSwitchAndShape:
    def test_it_answers_only_while_the_feature_is_on(self, workspace, people):
        response = _client(people["owner"]).get(_url(workspace))

        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert response.data["error_code"] == "approvals_switched_off"

        WorkspaceFeature.objects.create(workspace=workspace, key="approvals", is_enabled=False)
        assert _client(people["owner"]).get(_url(workspace)).status_code == status.HTTP_403_FORBIDDEN

    def test_someone_outside_the_workspace_is_refused(self, workspace, approvals_on):
        stranger = User.objects.create(email="stranger@approvals.test", username="stranger")

        assert _client(stranger).get(_url(workspace)).status_code == status.HTTP_403_FORBIDDEN

    def test_an_unauthenticated_request_is_refused(self, workspace, approvals_on):
        assert APIClient().get(_url(workspace)).status_code in (
            status.HTTP_401_UNAUTHORIZED,
            status.HTTP_403_FORBIDDEN,
        )

    def test_a_card_has_what_the_app_shows(self, workspace, project, people, approvals_on):
        issue = _acceptance(project, people["owner"], "Label artwork", target_date=SOON)
        _workflow(issue, people["owner"], people["anna"], people["bartek"])
        _add_version(issue, people["owner"], "Label.pdf")
        _add_version(issue, people["owner"], "Label.pdf")

        data = _list(people["owner"], workspace)

        assert data["count"] == 1 and data["limit"] == 50 and data["offset"] == 0
        assert data["stages"] == ["preparation", "in_approval", "corrections_requested", "approved"]
        assert data["section_counts"] == {"all": 1, "waiting": 0, "owned": 1}
        assert data["stage_counts"] == {
            "preparation": 0,
            "in_approval": 1,
            "corrections_requested": 0,
            "approved": 0,
        }
        (card,) = data["results"]
        assert card["issue_id"] == str(issue.id)
        assert card["project_id"] == str(project.id) and card["project_identifier"] == "ACC"
        assert card["sequence_id"] == issue.sequence_id and card["name"] == "Label artwork"
        assert card["status"] == "in_approval" and card["due_date"] == SOON
        assert card["owner_ids"] == [str(people["owner"].id)]
        assert card["current_version"] == 2 and card["version_count"] == 2
        assert card["document"]["name"] == "Label.pdf" and card["document"]["version_number"] == 2
        assert card["document"]["mime_type"] == "application/pdf"
        assert [(step["name"], step["status"]) for step in card["steps"]] == [
            ("Step 1", "available"),
            ("Step 2", "waiting"),
        ]
        assert card["steps"][0]["approver_id"] == str(people["anna"].id)
        assert card["step_count"] == 2 and card["approved_step_count"] == 0
        assert card["my_available_step_ids"] == []

    def test_an_acceptance_without_a_version_has_no_file(self, workspace, project, people, approvals_on):
        _acceptance(project, people["owner"], "Empty")

        (card,) = _list(people["owner"], workspace)["results"]

        assert card["status"] == "preparation" and card["current_version"] is None
        assert card["version_count"] == 0 and card["document"] is None

    def test_other_work_items_are_not_acceptances(self, workspace, project, people, approvals_on):
        Issue.objects.create(
            name="Task", project=project, workspace=workspace, state=State.objects.get(project=project, group="started")
        )

        assert _list(people["owner"], workspace)["count"] == 0


@pytest.mark.contract
@pytest.mark.django_db
class TestSectionsAndStages:
    def test_waiting_for_my_approval_are_the_steps_i_can_approve_now(self, workspace, stages, people, approvals_on):
        data = _list(people["anna"], workspace, section="waiting")

        assert _names(data) == ["Review"], "corrections pause the step, an approved one is not waiting"
        assert data["results"][0]["my_available_step_ids"] == [data["results"][0]["steps"][0]["id"]]
        # Bartek's step is behind Anna's
        assert _list(people["bartek"], workspace, section="waiting")["count"] == 0

        _approve(stages["review"], people["anna"], "Step 1")
        assert _list(people["anna"], workspace, section="waiting")["count"] == 0
        assert _names(_list(people["bartek"], workspace, section="waiting")) == ["Review"]

    def test_owned_by_me(self, workspace, stages, people, approvals_on):
        assert sorted(_names(_list(people["owner"], workspace, section="owned"))) == [
            "Done",
            "Fixing",
            "Prep",
            "Review",
        ]
        assert _list(people["anna"], workspace, section="owned")["count"] == 0

    def test_a_group_owner_owns(self, workspace, project, stages, people, approvals_on):
        team = UserGroup.objects.create(workspace=workspace, name="Marketing", kind=GroupKind.GROUP)
        UserGroupMember.objects.create(workspace=workspace, group=team, user=people["bystander"])
        IssueGroupAssignee.objects.create(issue=stages["prep"], group=team, project=project, workspace=workspace)

        assert _names(_list(people["bystander"], workspace, section="owned")) == ["Prep"]

    def test_section_counts_ignore_the_filters(self, workspace, stages, people, approvals_on):
        data = _list(people["anna"], workspace, stage="approved", search="nothing like it")

        assert data["count"] == 0
        assert data["section_counts"] == {"all": 4, "waiting": 1, "owned": 0}

    def test_the_stage_of_a_card_is_the_status_of_its_acceptance(self, workspace, stages, people, approvals_on):
        data = _list(people["owner"], workspace)

        assert {item["name"]: item["status"] for item in data["results"]} == {
            "Prep": "preparation",
            "Review": "in_approval",
            "Fixing": "corrections_requested",
            "Done": "approved",
        }
        assert data["stage_counts"] == {
            "preparation": 1,
            "in_approval": 1,
            "corrections_requested": 1,
            "approved": 1,
        }

    def test_the_stage_filter_narrows_the_list_but_not_the_counts_of_the_columns(
        self, workspace, stages, people, approvals_on
    ):
        data = _list(people["owner"], workspace, stage="in_approval,corrections_requested")

        assert sorted(_names(data)) == ["Fixing", "Review"] and data["count"] == 2
        assert data["stage_counts"]["preparation"] == 1 and data["stage_counts"]["approved"] == 1

    def test_the_step_statuses_follow_the_engine(self, workspace, stages, people, approvals_on):
        cards = {item["name"]: item for item in _list(people["owner"], workspace)["results"]}

        assert [step["status"] for step in cards["Done"]["steps"]] == ["approved"]
        assert cards["Done"]["approved_step_count"] == 1
        # corrections pause every step
        assert [step["status"] for step in cards["Fixing"]["steps"]] == ["waiting"]
        assert [step["status"] for step in cards["Prep"]["steps"]] == ["waiting"]


@pytest.mark.contract
@pytest.mark.django_db
class TestFilters:
    def test_by_owner(self, workspace, project, stages, people, approvals_on):
        other = _acceptance(project, people["bartek"], "Bartek's")

        data = _list(people["owner"], workspace, owner=str(people["bartek"].id))

        assert _names(data) == ["Bartek's"] and data["results"][0]["issue_id"] == str(other.id)

    def test_by_approver(self, workspace, stages, people, approvals_on):
        assert _names(_list(people["owner"], workspace, approver=str(people["bartek"].id))) == ["Review"]
        assert sorted(_names(_list(people["owner"], workspace, approver=str(people["anna"].id)))) == [
            "Done",
            "Fixing",
            "Prep",
            "Review",
        ]

    def test_by_project(self, workspace, create_user, stages, people, approvals_on):
        other = _project(workspace, create_user, "Leaflets", "LEA")
        ProjectMember.objects.create(
            project=other, member=people["owner"], workspace=workspace, role=MEMBER, is_active=True
        )
        _acceptance(other, people["owner"], "Leaflet")

        assert _names(_list(people["owner"], workspace, project=str(other.id))) == ["Leaflet"]
        assert _list(people["owner"], workspace)["count"] == 5

    def test_by_due_date(self, workspace, stages, people, approvals_on):
        assert _names(_list(people["owner"], workspace, due_from=str(SOON))) == ["Review", "Prep"]
        assert _names(_list(people["owner"], workspace, due_to=str(YESTERDAY))) == ["Done", "Fixing"]
        assert _names(_list(people["owner"], workspace, due_from=str(SOON), due_to=str(SOON))) == ["Review"]

    def test_overdue_leaves_out_what_is_approved(self, workspace, stages, people, approvals_on):
        assert _names(_list(people["owner"], workspace, overdue="true")) == ["Fixing"]

    def test_search_by_name_key_and_file(self, workspace, stages, people, approvals_on):
        assert _names(_list(people["owner"], workspace, search="revi")) == ["Review"]
        review = stages["review"]
        assert _names(_list(people["owner"], workspace, search=f"acc-{review.sequence_id}")) == ["Review"]
        assert _names(_list(people["owner"], workspace, search="Fixing.pdf")) == ["Fixing"]
        assert _list(people["owner"], workspace, search="no such thing")["count"] == 0

    @pytest.mark.parametrize(
        "params, code",
        [
            ({"section": "sent"}, "invalid_section"),
            ({"stage": "done"}, "invalid_stage"),
            ({"owner": "me"}, "invalid_owner"),
            ({"due_from": "tomorrow"}, "invalid_due_from"),
            ({"order_by": "random"}, "invalid_order_by"),
        ],
    )
    def test_an_unusable_filter_is_named(self, workspace, people, approvals_on, params, code):
        response = _client(people["owner"]).get(_url(workspace), params)

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data["error_code"] == code


@pytest.mark.contract
@pytest.mark.django_db
class TestOrderAndPages:
    def test_the_nearest_due_date_comes_first_and_undated_ones_last(self, workspace, project, people, approvals_on):
        _acceptance(project, people["owner"], "Undated")
        _acceptance(project, people["owner"], "Later", target_date=LATER)
        _acceptance(project, people["owner"], "Soon", target_date=SOON)

        assert _names(_list(people["owner"], workspace)) == ["Soon", "Later", "Undated"]

    def test_by_name(self, workspace, project, people, approvals_on):
        for name in ("Charlie", "Alpha", "Bravo"):
            _acceptance(project, people["owner"], name)

        assert _names(_list(people["owner"], workspace, order_by="name")) == ["Alpha", "Bravo", "Charlie"]

    def test_by_last_change(self, workspace, project, people, approvals_on):
        first = _acceptance(project, people["owner"], "First")
        _acceptance(project, people["owner"], "Second")
        first.approval.save()

        assert _names(_list(people["owner"], workspace, order_by="-updated")) == ["First", "Second"]

    def test_pages_do_not_repeat_or_skip_a_card(self, workspace, project, people, approvals_on):
        for index in range(5):
            _acceptance(project, people["owner"], f"Item {index}", target_date=SOON)

        first = _list(people["owner"], workspace, limit=2)
        second = _list(people["owner"], workspace, limit=2, offset=2)
        third = _list(people["owner"], workspace, limit=2, offset=4)

        assert first["count"] == second["count"] == third["count"] == 5
        assert (first["limit"], second["offset"], third["offset"]) == (2, 2, 4)
        names = _names(first) + _names(second) + _names(third)
        assert len(names) == 5 and len(set(names)) == 5
        assert _list(people["owner"], workspace, limit=2, offset=10)["results"] == []

    def test_the_limit_has_a_ceiling_and_a_bad_offset_is_zero(self, workspace, project, people, approvals_on):
        _acceptance(project, people["owner"], "One")

        data = _list(people["owner"], workspace, limit=100000, offset="x")

        assert data["limit"] == 200 and data["offset"] == 0 and data["count"] == 1


@pytest.mark.contract
@pytest.mark.django_db
class TestWhoSeesWhat:
    def test_projects_the_person_is_not_a_member_of_stay_hidden(self, workspace, project, people, approvals_on):
        hidden = _project(workspace, people["owner"], "Secret", "SEC")
        _acceptance(hidden, people["owner"], "Secret label")
        _acceptance(project, people["owner"], "Open label")

        assert _names(_list(people["anna"], workspace)) == ["Open label"]
        assert _list(people["anna"], workspace, project=str(hidden.id))["count"] == 0

    def test_an_inactive_membership_sees_nothing(self, workspace, project, people, approvals_on):
        _acceptance(project, people["owner"], "Label")
        ProjectMember.objects.filter(project=project, member=people["anna"]).update(is_active=False)

        assert _list(people["anna"], workspace)["count"] == 0

    def test_deleted_and_archived_work_are_left_out(self, workspace, project, create_user, people, approvals_on):
        gone = _acceptance(project, people["owner"], "Deleted")
        archived = _acceptance(project, people["owner"], "Archived")
        _acceptance(project, people["owner"], "Kept")
        Issue.objects.filter(pk=gone.pk).update(deleted_at=timezone.now())
        Issue.objects.filter(pk=archived.pk).update(archived_at=timezone.now())
        old = _project(workspace, create_user, "Old", "OLD")
        ProjectMember.objects.create(
            project=old, member=people["owner"], workspace=workspace, role=MEMBER, is_active=True
        )
        _acceptance(old, people["owner"], "In an archived project")
        Project.objects.filter(pk=old.pk).update(archived_at=timezone.now())

        data = _list(people["owner"], workspace)

        assert _names(data) == ["Kept"] and data["count"] == 1
        assert data["section_counts"]["all"] == 1

    def test_a_soft_deleted_step_does_not_make_an_acceptance_waiting(
        self, workspace, project, stages, people, approvals_on
    ):
        from plane.db.models import ApprovalStep

        ApprovalStep.objects.filter(approval__issue=stages["review"], approver=people["anna"]).update(
            deleted_at=timezone.now()
        )

        assert _list(people["anna"], workspace, section="waiting")["count"] == 0

    def test_a_restricted_guest_sees_what_they_created_approve_or_own(self, workspace, project, people, approvals_on):
        guest, owner = people["guest"], people["owner"]
        _acceptance(project, owner, "Not for guests")
        own = _acceptance(project, owner, "Made by the guest", created_by=guest)
        approver = _acceptance(project, owner, "Guest approves")
        _workflow(approver, owner, guest)
        _add_version(approver, owner)
        assigned = _acceptance(project, guest, "Guest owns")

        data = _list(guest, workspace)

        assert sorted(_names(data)) == ["Guest approves", "Guest owns", "Made by the guest"]
        assert data["section_counts"] == {"all": 3, "waiting": 1, "owned": 1}
        assert _names(_list(guest, workspace, section="waiting")) == ["Guest approves"]
        assert _names(_list(guest, workspace, section="owned")) == ["Guest owns"]
        assert str(own.id) in {item["issue_id"] for item in data["results"]}
        assert str(assigned.id) in {item["issue_id"] for item in data["results"]}

    def test_a_guest_of_a_project_that_shows_everything_sees_everything(self, workspace, project, people, approvals_on):
        _acceptance(project, people["owner"], "Open to guests")
        Project.objects.filter(pk=project.pk).update(guest_view_all_features=True)

        assert _names(_list(people["guest"], workspace)) == ["Open to guests"]

    def test_a_workspace_admin_who_is_a_guest_of_a_project_sees_everything_of_it(
        self, workspace, create_user, people, approvals_on
    ):
        project = _project(workspace, people["owner"], "Closed", "CLO")
        ProjectMember.objects.create(
            project=project, member=create_user, workspace=workspace, role=GUEST, is_active=True
        )
        _acceptance(project, people["owner"], "Someone else's")

        assert _names(_list(create_user, workspace)) == ["Someone else's"]


@pytest.mark.contract
@pytest.mark.django_db
class TestQueries:
    def _scenario(self, project, people, size):
        for index in range(size):
            issue = _acceptance(project, people["owner"], f"Label {index}", target_date=SOON)
            _workflow(issue, people["owner"], people["anna"], people["bartek"])
            _add_version(issue, people["owner"], f"Label {index}.pdf")

    def test_the_number_of_queries_does_not_grow_with_the_acceptances(self, workspace, project, people, approvals_on):
        self._scenario(project, people, 2)
        with CaptureQueriesContext(connection) as few:
            small = _list(people["anna"], workspace, limit=200)

        self._scenario(project, people, 8)
        with CaptureQueriesContext(connection) as many:
            large = _list(people["anna"], workspace, limit=200)

        assert small["count"] == 2 and large["count"] == 10
        assert all(len(card["steps"]) == 2 for card in large["results"])
        assert len(many.captured_queries) == len(few.captured_queries)
        assert len(few.captured_queries) <= 25
