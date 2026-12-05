# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""
Approvers suggested from RACI and delegation of a step (C8a) through their endpoints, on the worked example of the
acceptance tests: who may be suggested, who may hand a step to whom, a decided step, the history and the
notification of the new approver.
"""

# Imported pytest fixtures are requested by parameter name, which F811 misreads as redefinition.
# ruff: noqa: F811

from unittest import mock

import pytest
from rest_framework import status

from plane.bgtasks.approval_notification_task import notify_approval_events
from plane.db.models import (
    ApprovalEvent,
    ApprovalStep,
    ApprovalVersion,
    GroupKind,
    Issue,
    IssueActivity,
    IssueAssignee,
    IssueRaci,
    Notification,
    Project,
    ProjectMember,
    State,
    User,
    UserGroup,
    UserGroupMember,
    WorkspaceFeature,
    WorkspaceMember,
)
from plane.tests.contract.app.test_approval_app import (  # noqa: F401 - the fixtures of the acceptance tests
    _add_version,
    _approve,
    _approve_ok,
    _client,
    _no_broker,
    _read,
    _set_worked_example,
    _steps,
    _url,
    acceptance,
    approval_type,
    people,
    project,
)

ADMIN = 20


@pytest.fixture(autouse=True)
def _tasks_run_in_line(db):
    """The notification task runs as the transaction commits; its web address cache is not under test."""
    with (
        mock.patch(
            "plane.bgtasks.approval_notification_task.notify_approval_events.delay",
            side_effect=lambda **kwargs: notify_approval_events(**kwargs),
        ),
        mock.patch("plane.bgtasks.approval_notification_task.redis_instance"),
    ):
        yield


def _department(workspace, name, code, members, is_active=True):
    group = UserGroup.objects.create(
        workspace=workspace, name=name, code=code, kind=GroupKind.DEPARTMENT, is_active=is_active
    )
    for user in members:
        UserGroupMember.objects.create(workspace=workspace, group=group, user=user)
    return group


def _raci_on(workspace, issue, group, role):
    WorkspaceFeature.objects.get_or_create(workspace=workspace, key="raci", defaults={"is_enabled": True})
    project = issue.project
    if not project.is_raci_enabled:
        project.is_raci_enabled = True
        project.save()
    IssueRaci.objects.create(issue=issue, group=group, role=role, project=project, workspace=workspace)


def _todo(project):
    return State.objects.get(project=project, group="unstarted")


def _suggestions(issue, user):
    return _client(user).get(_url(issue, "approver-suggestions/"))


def _suggested(response):
    return {person["id"] for person in response.data["people"]}


@pytest.mark.contract
@pytest.mark.django_db
class TestApproverSuggestions:
    def test_the_people_of_the_approver_departments_are_suggested(self, acceptance, people, workspace):
        packaging = _department(workspace, "Packaging", "PK", [people["anna"], people["bartek"], people["guest"]])
        quality = _department(workspace, "Quality", "QA", [people["celina"]])
        _raci_on(workspace, acceptance, packaging, "approver")
        _raci_on(workspace, acceptance, quality, "responsible")

        response = _suggestions(acceptance, people["owner"])

        assert response.status_code == status.HTTP_200_OK, response.data
        assert response.data["raci_enabled"] is True and response.data["source"] == "issue"
        assert [department["id"] for department in response.data["departments"]] == [str(packaging.id)]
        # a guest who is a member of the project may be an approver (decision 3); a department that is only
        # responsible, and a person outside the departments, are not suggested
        assert _suggested(response) == {str(people[name].id) for name in ("anna", "bartek", "guest")}
        by_id = {person["id"]: person for person in response.data["people"]}
        assert by_id[str(people["guest"].id)]["is_guest"] is True
        assert by_id[str(people["anna"].id)]["is_guest"] is False
        assert response.data["people"][-1]["id"] == str(people["guest"].id), "members before guests"

    def test_nothing_is_applied(self, acceptance, people, workspace):
        _raci_on(workspace, acceptance, _department(workspace, "Packaging", "PK", [people["anna"]]), "approver")
        before = list(ApprovalStep.objects.filter(approval__issue=acceptance).values_list("id", "approver_id"))

        assert _suggestions(acceptance, people["owner"]).status_code == status.HTTP_200_OK

        assert list(ApprovalStep.objects.filter(approval__issue=acceptance).values_list("id", "approver_id")) == before

    def test_a_person_who_already_approves_a_step_comes_last(self, acceptance, people, workspace):
        # the one step of a new acceptance is approved by its owner
        group = _department(workspace, "Packaging", "PK", [people["owner"], people["anna"]])
        _raci_on(workspace, acceptance, group, "approver")

        response = _suggestions(acceptance, people["owner"])

        assert [person["id"] for person in response.data["people"]] == [str(people["anna"].id), str(people["owner"].id)]
        assert [person["already_approver"] for person in response.data["people"]] == [False, True]

    def test_someone_who_is_not_a_member_of_the_project_is_not_suggested(self, acceptance, people, workspace):
        outsider = User.objects.create(email="outsider@acceptance.test", username="outsider@acceptance.test")
        WorkspaceMember.objects.create(workspace=workspace, member=outsider, role=15)
        left = ProjectMember.objects.get(project=acceptance.project, member=people["bystander"])
        left.is_active = False
        left.save()
        group = _department(workspace, "Packaging", "PK", [people["anna"], outsider, people["bystander"]])
        _raci_on(workspace, acceptance, group, "approver")

        response = _suggestions(acceptance, people["owner"])

        assert _suggested(response) == {str(people["anna"].id)}

    def test_inactive_people_are_not_suggested(self, acceptance, people, workspace):
        _raci_on(
            workspace,
            acceptance,
            _department(workspace, "Packaging", "PK", [people["anna"], people["bartek"]]),
            "approver",
        )
        User.objects.filter(pk=people["bartek"].pk).update(is_active=False)

        assert _suggested(_suggestions(acceptance, people["owner"])) == {str(people["anna"].id)}

    def test_the_departments_of_the_parent_count_when_the_work_item_has_none(
        self, acceptance, people, workspace, project
    ):
        parent = Issue.objects.create(name="Launch", project=project, workspace=workspace, state=_todo(project))
        Issue.objects.filter(pk=acceptance.pk).update(parent=parent)
        _raci_on(workspace, parent, _department(workspace, "Packaging", "PK", [people["anna"]]), "approver")

        response = _suggestions(acceptance, people["owner"])

        assert response.data["source"] == "parent"
        assert _suggested(response) == {str(people["anna"].id)}

    def test_the_work_items_own_departments_win_over_the_parents(self, acceptance, people, workspace, project):
        parent = Issue.objects.create(name="Launch", project=project, workspace=workspace, state=_todo(project))
        Issue.objects.filter(pk=acceptance.pk).update(parent=parent)
        _raci_on(workspace, parent, _department(workspace, "Packaging", "PK", [people["anna"]]), "approver")
        _raci_on(workspace, acceptance, _department(workspace, "Quality", "QA", [people["celina"]]), "approver")

        response = _suggestions(acceptance, people["owner"])

        assert response.data["source"] == "issue"
        assert _suggested(response) == {str(people["celina"].id)}

    def test_nothing_is_suggested_while_raci_is_off_or_nobody_approves(self, acceptance, people, workspace):
        group = _department(workspace, "Packaging", "PK", [people["anna"]])
        assert _suggestions(acceptance, people["owner"]).data == {
            "raci_enabled": False,
            "source": None,
            "departments": [],
            "people": [],
        }

        _raci_on(workspace, acceptance, group, "responsible")
        response = _suggestions(acceptance, people["owner"])
        assert response.data["raci_enabled"] is True and response.data["source"] is None
        assert response.data["people"] == []

    def test_a_department_that_is_switched_off_has_nobody_to_suggest(self, acceptance, people, workspace):
        group = _department(workspace, "Packaging", "PK", [people["anna"]], is_active=False)
        _raci_on(workspace, acceptance, group, "approver")

        response = _suggestions(acceptance, people["owner"])

        assert response.data["people"] == [] and response.data["departments"] == []

    def test_only_owners_and_project_admins_may_ask(self, acceptance, people, session_client):
        assert _suggestions(acceptance, people["owner"]).status_code == status.HTTP_200_OK
        assert _suggestions(acceptance, people["bystander"]).status_code == status.HTTP_403_FORBIDDEN
        assert _suggestions(acceptance, people["guest"]).status_code == status.HTTP_403_FORBIDDEN
        # the project admin of the fixtures is not an owner of the acceptance
        assert session_client.get(_url(acceptance, "approver-suggestions/")).status_code == status.HTTP_200_OK

    def test_a_work_item_that_is_not_an_acceptance_answers_404(self, people, workspace, project):
        issue = Issue.objects.create(name="Plain", project=project, workspace=workspace, state=_todo(project))

        response = _client(people["owner"]).get(_url(issue, "approver-suggestions/"))

        assert response.status_code == status.HTTP_404_NOT_FOUND


@pytest.fixture
def departments(workspace, people):
    """Packaging: anna, bartek and the guest; Quality: celina. Darek, the owner and the bystander have none."""
    return {
        "packaging": _department(workspace, "Packaging", "PK", [people["anna"], people["bartek"], people["guest"]]),
        "quality": _department(workspace, "Quality", "QA", [people["celina"]]),
    }


@pytest.fixture
def running(acceptance, people, departments):
    """The worked example with version 1 in approval: Treść (anna) and Właściciel (owner) can be approved."""
    _set_worked_example(acceptance, people)
    _add_version(acceptance, people, 1)
    return _read(acceptance, people["owner"])


def _delegate(issue, user, data, step_name, to):
    step = _steps(data)[step_name]
    body = {"approver_id": str(to.id) if hasattr(to, "id") else to}
    return _client(user).post(_url(issue, f"steps/{step['id']}/delegate/"), body, format="json")


def _approver_of(data, step_name):
    return _steps(data)[step_name]["approver_id"]


@pytest.mark.contract
@pytest.mark.django_db
class TestDelegation:
    def test_the_approver_hands_a_step_to_someone_in_the_same_department(self, acceptance, people, running):
        response = _delegate(acceptance, people["anna"], running, "Treść", people["bartek"])

        assert response.status_code == status.HTTP_200_OK, response.data
        step = _steps(response.data)["Treść"]
        assert step["approver_id"] == str(people["bartek"].id)
        assert step["status"] == "available", "the step is as it was; only its approver changed"
        # the sub-item is assigned to the new approver only
        assignees = set(IssueAssignee.objects.filter(issue_id=step["issue_id"]).values_list("assignee_id", flat=True))
        assert assignees == {people["bartek"].id}
        # the latest version's copy of the workflow follows
        snapshot = ApprovalVersion.objects.get(approval__issue=acceptance, number=1).workflow_snapshot
        assert {entry["name"]: entry["approver"] for entry in snapshot}["Treść"] == str(people["bartek"].id)
        # and only the new approver can decide it now
        assert _approve(acceptance, people, response.data, "Treść", who=people["anna"]).status_code == 403
        approved = _approve(acceptance, people, response.data, "Treść", who=people["bartek"])
        assert approved.status_code == status.HTTP_200_OK, approved.data
        assert _steps(approved.data)["Treść"]["decision"]["decided_by"] == str(people["bartek"].id)

    def test_the_change_is_in_the_history_and_the_activity(self, acceptance, people, running):
        response = _delegate(acceptance, people["anna"], running, "Treść", people["bartek"])
        step = _steps(response.data)["Treść"]

        event = ApprovalEvent.objects.get(approval__issue=acceptance, verb="delegated")
        assert event.actor_id == people["anna"].id
        assert event.version.number == 1
        assert event.payload == {
            "step_id": step["id"],
            "step_name": "Treść",
            "from": str(people["anna"].id),
            "to": str(people["bartek"].id),
        }
        assert IssueActivity.objects.filter(issue=acceptance, verb="delegated", field="approval").count() == 1
        events = _client(people["owner"]).get(_url(acceptance, "events/")).data
        assert events[0]["verb"] == "delegated" and events[0]["payload"]["to"] == str(people["bartek"].id)

    def test_not_to_someone_in_another_department_or_without_one(self, acceptance, people, running):
        for target in (people["celina"], people["darek"]):
            response = _delegate(acceptance, people["anna"], running, "Treść", target)
            assert response.status_code == status.HTTP_403_FORBIDDEN
            assert response.data["error_code"] == "other_department"

        assert _approver_of(_read(acceptance, people["owner"]), "Treść") == str(people["anna"].id)
        assert not ApprovalEvent.objects.filter(approval__issue=acceptance, verb="delegated").exists()

    def test_an_approver_without_a_department_cannot_delegate_to_anyone(self, acceptance, people, running):
        # Prepress is Darek's, who belongs to no department
        response = _delegate(acceptance, people["darek"], running, "Prepress", people["anna"])

        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert response.data["error_code"] == "no_department"

    def test_a_project_admin_hands_a_step_to_any_member_of_the_project(
        self, acceptance, people, running, session_client
    ):
        response = session_client.post(
            _url(acceptance, f"steps/{_steps(running)['Prepress']['id']}/delegate/"),
            {"approver_id": str(people["celina"].id)},
            format="json",
        )

        assert response.status_code == status.HTTP_200_OK, response.data
        assert _approver_of(response.data, "Prepress") == str(people["celina"].id)

    def test_an_owner_delegates_within_the_approvers_department(self, acceptance, people, running):
        refused = _delegate(acceptance, people["owner"], running, "Treść", people["celina"])
        assert refused.status_code == status.HTTP_403_FORBIDDEN and refused.data["error_code"] == "other_department"

        response = _delegate(acceptance, people["owner"], running, "Treść", people["bartek"])

        assert response.status_code == status.HTTP_200_OK, response.data
        assert _approver_of(response.data, "Treść") == str(people["bartek"].id)

    def test_someone_who_is_not_the_approver_an_owner_or_an_admin_may_not(self, acceptance, people, running):
        for who in ("bystander", "bartek", "guest"):
            response = _delegate(acceptance, people[who], running, "Treść", people["bartek"])
            assert response.status_code in (status.HTTP_403_FORBIDDEN,), (who, response.data)
        assert _delegate(acceptance, people["bystander"], running, "Treść", people["bartek"]).data["error_code"] == (
            "delegate_not_allowed"
        )
        assert _approver_of(_read(acceptance, people["owner"]), "Treść") == str(people["anna"].id)

    def test_a_step_that_is_already_decided_cannot_be_delegated_and_keeps_its_decision(
        self, acceptance, people, running
    ):
        data = _approve_ok(acceptance, people, running, "Treść")

        for who in ("anna", "owner"):
            response = _delegate(acceptance, people[who], data, "Treść", people["bartek"])
            assert response.status_code == status.HTTP_409_CONFLICT
            assert response.data["error_code"] == "step_decided"

        after = _read(acceptance, people["owner"])
        assert _approver_of(after, "Treść") == str(people["anna"].id)
        assert _steps(after)["Treść"]["decision"]["decided_by"] == str(people["anna"].id)

    def test_handing_over_a_step_keeps_the_decisions_already_given(self, acceptance, people, running):
        data = _approve_ok(acceptance, people, running, "Treść")
        assert data["latest_version"]["decision_count"] == 1

        response = _delegate(acceptance, people["bartek"], data, "Prawne", people["anna"])

        assert response.status_code == status.HTTP_200_OK, response.data
        assert response.data["latest_version"]["decision_count"] == 1, "nothing is reset"
        assert _steps(response.data)["Treść"]["decision"]["decided_by"] == str(people["anna"].id)
        assert _approver_of(response.data, "Prawne") == str(people["anna"].id)

    def test_a_locked_step_can_be_delegated_and_the_next_version_keeps_the_new_approver(
        self, acceptance, people, running
    ):
        # Prawne waits for Treść; it is Bartek's, who hands it to Anna of the same department
        response = _delegate(acceptance, people["bartek"], running, "Prawne", people["anna"])
        assert response.status_code == status.HTTP_200_OK, response.data

        _add_version(acceptance, people, 2)

        assert _approver_of(_read(acceptance, people["owner"]), "Prawne") == str(people["anna"].id)

    def test_before_the_first_version_too(self, acceptance, people, departments):
        data = _set_worked_example(acceptance, people)

        response = _delegate(acceptance, people["anna"], data, "Treść", people["bartek"])

        assert response.status_code == status.HTTP_200_OK, response.data
        assert _approver_of(response.data, "Treść") == str(people["bartek"].id)

    def test_the_new_approver_must_be_a_member_of_the_project(self, acceptance, people, running, workspace):
        stranger = User.objects.create(email="stranger@acceptance.test", username="stranger@acceptance.test")
        WorkspaceMember.objects.create(workspace=workspace, member=stranger, role=15)
        UserGroupMember.objects.create(workspace=workspace, group=UserGroup.objects.get(code="PK"), user=stranger)

        response = _delegate(acceptance, people["anna"], running, "Treść", stranger)

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data["error_code"] == "invalid_approver"

    def test_the_new_approver_is_required_and_must_be_another_person(self, acceptance, people, running):
        missing = _client(people["anna"]).post(
            _url(acceptance, f"steps/{_steps(running)['Treść']['id']}/delegate/"), {}, format="json"
        )
        assert missing.status_code == status.HTTP_400_BAD_REQUEST
        assert missing.data["error_code"] == "approver_required"

        same = _delegate(acceptance, people["anna"], running, "Treść", people["anna"])
        assert same.status_code == status.HTTP_400_BAD_REQUEST and same.data["error_code"] == "same_approver"

        garbage = _delegate(acceptance, people["anna"], running, "Treść", "not-a-uuid")
        assert garbage.status_code == status.HTTP_400_BAD_REQUEST and garbage.data["error_code"] == "invalid_approver"

    def test_a_guest_in_the_department_can_take_a_step_and_then_sees_the_acceptance(self, acceptance, people, running):
        response = _delegate(acceptance, people["anna"], running, "Treść", people["guest"])

        assert response.status_code == status.HTTP_200_OK, response.data
        assert _client(people["guest"]).get(_url(acceptance)).status_code == status.HTTP_200_OK

    def test_a_step_of_another_acceptance_or_an_unknown_one_is_not_found(self, acceptance, people, running):
        response = _client(people["anna"]).post(
            _url(acceptance, "steps/6f1b1d9e-0000-4000-8000-000000000000/delegate/"),
            {"approver_id": str(people["bartek"].id)},
            format="json",
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_someone_outside_the_project_is_refused(self, acceptance, people, running, workspace):
        outsider = User.objects.create(email="outside@acceptance.test", username="outside@acceptance.test")
        WorkspaceMember.objects.create(workspace=workspace, member=outsider, role=15)

        response = _delegate(acceptance, outsider, running, "Treść", people["bartek"])

        assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.contract
@pytest.mark.django_db
class TestDelegationReads:
    def test_the_acceptance_lists_the_steps_the_caller_may_hand_over(self, acceptance, people, running, session_client):
        by_name = _steps(running)

        assert _read(acceptance, people["anna"])["delegable_step_ids"] == [by_name["Treść"]["id"]]
        assert _read(acceptance, people["bystander"])["delegable_step_ids"] == []
        # an owner and a project admin may start on every step
        everything = sorted(step["id"] for step in running["steps"])
        assert sorted(_read(acceptance, people["owner"])["delegable_step_ids"]) == everything
        assert sorted(session_client.get(_url(acceptance)).data["delegable_step_ids"]) == everything

    def test_a_decided_step_is_not_listed(self, acceptance, people, running):
        data = _approve_ok(acceptance, people, running, "Treść")

        assert _read(acceptance, people["anna"])["delegable_step_ids"] == []
        assert _steps(data)["Treść"]["id"] not in _read(acceptance, people["owner"])["delegable_step_ids"]

    def test_the_candidates_are_the_approvers_department_without_the_approver(self, acceptance, people, running):
        step_id = _steps(running)["Treść"]["id"]

        response = _client(people["anna"]).get(_url(acceptance, f"steps/{step_id}/delegates/"))

        assert response.status_code == status.HTTP_200_OK, response.data
        found = {candidate["id"] for candidate in response.data["candidates"]}
        assert found == {str(people["bartek"].id), str(people["guest"].id)}
        assert {candidate["department_id"] for candidate in response.data["candidates"]} == {
            str(UserGroup.objects.get(code="PK").id)
        }

    def test_a_project_admin_may_choose_anyone_in_the_project(self, acceptance, people, running, session_client):
        step_id = _steps(running)["Prepress"]["id"]

        response = session_client.get(_url(acceptance, f"steps/{step_id}/delegates/"))

        found = {candidate["id"] for candidate in response.data["candidates"]}
        assert str(people["darek"].id) not in found, "not the current approver"
        assert {str(people[name].id) for name in ("anna", "bartek", "celina", "owner", "bystander")} <= found

    def test_an_approver_without_a_department_and_a_stranger_get_nobody(self, acceptance, people, running):
        step_id = _steps(running)["Prepress"]["id"]

        for who in ("darek", "bystander"):
            response = _client(people[who]).get(_url(acceptance, f"steps/{step_id}/delegates/"))
            assert response.status_code == status.HTTP_200_OK
            assert response.data == {"candidates": []}, who

    def test_a_decided_step_has_no_candidates(self, acceptance, people, running):
        data = _approve_ok(acceptance, people, running, "Treść")
        step_id = _steps(data)["Treść"]["id"]

        response = _client(people["anna"]).get(_url(acceptance, f"steps/{step_id}/delegates/"))

        assert response.data == {"candidates": []}


@pytest.mark.contract
@pytest.mark.django_db
class TestDelegationNotification:
    def _entries(self, issue, user):
        return list(Notification.objects.filter(receiver=user, entity_identifier=issue.id, entity_name="issue"))

    def test_the_new_approver_is_told_and_the_person_who_handed_it_over_is_not(
        self, acceptance, people, running, django_capture_on_commit_callbacks
    ):
        Notification.objects.all().delete()

        with django_capture_on_commit_callbacks(execute=True):
            response = _delegate(acceptance, people["anna"], running, "Treść", people["bartek"])
        assert response.status_code == status.HTTP_200_OK, response.data

        entries = self._entries(acceptance, people["bartek"])
        assert len(entries) == 1
        assert entries[0].triggered_by_id == people["anna"].id
        assert entries[0].data["approval"] == {"event": "delegated", "version": 1, "steps": ["Treść"]}
        assert entries[0].data["issue_activity"]["verb"] == "delegated"
        assert entries[0].data["issue_activity"]["new_value"] == "Treść"
        told = {name: len(self._entries(acceptance, user)) for name, user in people.items() if name != "bartek"}
        assert set(told.values()) == {0}, told

    def test_someone_who_delegates_on_behalf_of_the_approver_tells_only_the_new_approver(
        self, acceptance, people, running, django_capture_on_commit_callbacks
    ):
        Notification.objects.all().delete()

        with django_capture_on_commit_callbacks(execute=True):
            _delegate(acceptance, people["owner"], running, "Treść", people["bartek"])

        assert len(self._entries(acceptance, people["bartek"])) == 1
        assert self._entries(acceptance, people["anna"]) == [], "the history tells the previous approver"

    def test_a_guest_who_becomes_the_approver_is_told_though_they_see_only_their_own_work_items(
        self, acceptance, people, running, django_capture_on_commit_callbacks
    ):
        Project.objects.filter(pk=acceptance.project_id).update(guest_view_all_features=False)
        Notification.objects.all().delete()

        with django_capture_on_commit_callbacks(execute=True):
            _delegate(acceptance, people["anna"], running, "Treść", people["guest"])

        assert len(self._entries(acceptance, people["guest"])) == 1

    def test_a_refused_delegation_tells_nobody(self, acceptance, people, running, django_capture_on_commit_callbacks):
        Notification.objects.all().delete()

        with django_capture_on_commit_callbacks(execute=True):
            _delegate(acceptance, people["anna"], running, "Treść", people["celina"])

        assert Notification.objects.count() == 0
