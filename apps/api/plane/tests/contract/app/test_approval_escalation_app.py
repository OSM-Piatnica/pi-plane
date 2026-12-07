# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""
Escalation of approval steps after their due date (C8c): the periodic task is called directly with a fixed ``now``,
on acceptances set up through the endpoints of C1. The rules without a database are pinned by
``tests/unit/utils/test_approval_escalation.py``.
"""

# Imported pytest fixtures are requested by parameter name, which F811 misreads as redefinition.
# ruff: noqa: F811

import datetime
from unittest import mock

import pytest
import pytz

from plane.bgtasks.approval_escalation_task import escalate_overdue_approval_steps
from plane.db.models import (
    ApprovalEvent,
    ApprovalStep,
    EmailNotificationLog,
    GroupKind,
    GroupRole,
    Issue,
    IssueGroupAssignee,
    Notification,
    ProjectMember,
    UserGroup,
    UserGroupMember,
    UserNotificationPreference,
)
from plane.tests.contract.app.test_approval_app import (  # noqa: F401 - the fixtures of the acceptance tests
    _add_version,
    _approve_ok,
    _client,
    _no_broker,
    _read,
    _set_worked_example,
    _url,
    acceptance,
    approval_type,
    people,
    project,
)
from plane.utils.approval.notifications import SENDER

DUE = datetime.date(2026, 12, 3)
# the 10th at noon: the 3rd is long past, the 20th is not here yet
NOW = pytz.UTC.localize(datetime.datetime(2026, 12, 10, 12, 0))
LATER = datetime.date(2026, 12, 20)


@pytest.fixture(autouse=True)
def _utc_and_no_web_cache(project):
    type(project).objects.filter(pk=project.pk).update(timezone="UTC")
    with mock.patch("plane.bgtasks.approval_escalation_task._remember_web_url"):
        yield


def _due(acceptance, name, date):
    """The due date of a step is the one of its sub-item."""
    step = ApprovalStep.objects.get(approval__issue=acceptance, name=name)
    Issue.objects.filter(pk=step.issue_id).update(target_date=date)
    return step


def _setup(acceptance, people, commit, **dues):
    """The worked example with a first version; ``dues`` is ``{step name: due date}``."""
    _set_worked_example(acceptance, people)
    for name, date in dues.items():
        _due(acceptance, name, date)
    with commit(execute=True):
        _add_version(acceptance, people, 1)
    Notification.objects.all().delete()
    EmailNotificationLog.objects.all().delete()
    return _read(acceptance, people["owner"])


def _escalations(acceptance):
    return list(ApprovalEvent.objects.filter(approval__issue=acceptance, verb="escalated").order_by("created_at"))


def _told(acceptance, people):
    return {
        name: [entry.data["approval"]["event"] for entry in Notification.objects.filter(receiver=user)]
        for name, user in people.items()
        if Notification.objects.filter(receiver=user, entity_identifier=acceptance.id).exists()
    }


def _department(workspace, members, heads=(), name="Packaging", code="PK"):
    group = UserGroup.objects.create(
        workspace=workspace, name=name, code=code, kind=GroupKind.DEPARTMENT, is_active=True
    )
    for person in members:
        UserGroupMember.objects.create(workspace=workspace, group=group, user=person)
    for person in heads:
        UserGroupMember.objects.create(workspace=workspace, group=group, user=person, role=GroupRole.ADMIN)
    return group


@pytest.mark.contract
@pytest.mark.django_db
class TestWhichStepsAreEscalated:
    def test_an_available_step_after_its_due_date_is_escalated_and_the_owner_and_approver_are_told(
        self, acceptance, people, django_capture_on_commit_callbacks
    ):
        _setup(acceptance, people, django_capture_on_commit_callbacks, Treść=DUE)

        assert escalate_overdue_approval_steps(now=NOW) == 1

        events = _escalations(acceptance)
        assert len(events) == 1
        event = events[0]
        assert event.actor_id is None
        assert event.version.number == 1
        assert event.payload["step_name"] == "Treść" and event.payload["due_date"] == "2026-12-03"
        assert event.payload["version"] == 1
        # the owner and the approver of Treść hear it, nobody else
        assert _told(acceptance, people) == {"owner": ["escalated"], "anna": ["escalated"]}
        entry = Notification.objects.get(receiver=people["anna"])
        assert entry.sender == SENDER
        assert entry.triggered_by_id is None
        assert entry.project_id == acceptance.project_id
        assert entry.data["issue"]["id"] == str(acceptance.id)
        assert entry.data["issue_activity"]["field"] == "approval"
        assert entry.data["issue_activity"]["verb"] == "escalated"
        assert entry.data["issue_activity"]["new_value"] == "Treść"
        assert entry.data["approval"] == {"event": "escalated", "version": 1, "steps": ["Treść"]}

    def test_the_history_endpoint_shows_the_event_without_an_actor(
        self, acceptance, people, django_capture_on_commit_callbacks
    ):
        _setup(acceptance, people, django_capture_on_commit_callbacks, Treść=DUE)
        escalate_overdue_approval_steps(now=NOW)

        response = _client(people["owner"]).get(_url(acceptance, "events/"))

        assert response.status_code == 200
        entries = [event for event in response.data if event["verb"] == "escalated"]
        assert len(entries) == 1
        assert entries[0]["actor"] is None
        assert entries[0]["payload"]["step_name"] == "Treść"

    def test_a_step_that_is_not_late_yet_is_left_alone(self, acceptance, people, django_capture_on_commit_callbacks):
        _setup(acceptance, people, django_capture_on_commit_callbacks, Treść=LATER)

        assert escalate_overdue_approval_steps(now=NOW) == 0
        assert _escalations(acceptance) == []
        assert Notification.objects.count() == 0

    def test_the_due_date_itself_is_still_in_time(self, acceptance, people, django_capture_on_commit_callbacks):
        _setup(acceptance, people, django_capture_on_commit_callbacks, Treść=DUE)
        evening_of_the_due_date = pytz.UTC.localize(datetime.datetime(2026, 12, 3, 23, 0))
        next_morning_early = pytz.UTC.localize(datetime.datetime(2026, 12, 4, 8, 0))

        assert escalate_overdue_approval_steps(now=evening_of_the_due_date) == 0
        assert escalate_overdue_approval_steps(now=next_morning_early) == 0
        assert escalate_overdue_approval_steps(now=pytz.UTC.localize(datetime.datetime(2026, 12, 4, 9, 0))) == 1

    def test_a_step_without_a_due_date_is_never_escalated(self, acceptance, people, django_capture_on_commit_callbacks):
        _setup(acceptance, people, django_capture_on_commit_callbacks)

        assert escalate_overdue_approval_steps(now=NOW) == 0

    def test_a_locked_step_is_not_late_because_it_cannot_be_approved_yet(
        self, acceptance, people, django_capture_on_commit_callbacks
    ):
        # Prepress waits for Prawne and Brand, which wait for Treść
        _setup(acceptance, people, django_capture_on_commit_callbacks, Prepress=DUE, Prawne=DUE)

        assert escalate_overdue_approval_steps(now=NOW) == 0
        assert _escalations(acceptance) == []

    def test_a_decided_step_is_not_escalated(self, acceptance, people, django_capture_on_commit_callbacks):
        data = _setup(acceptance, people, django_capture_on_commit_callbacks, Treść=DUE)
        with django_capture_on_commit_callbacks(execute=True):
            _approve_ok(acceptance, people, data, "Treść")
        Notification.objects.all().delete()

        assert escalate_overdue_approval_steps(now=NOW) == 0
        assert _escalations(acceptance) == []

    def test_the_step_a_decision_unlocked_is_escalated_when_it_is_late(
        self, acceptance, people, django_capture_on_commit_callbacks
    ):
        data = _setup(acceptance, people, django_capture_on_commit_callbacks, Prawne=DUE)
        with django_capture_on_commit_callbacks(execute=True):
            _approve_ok(acceptance, people, data, "Treść")
        Notification.objects.all().delete()

        assert escalate_overdue_approval_steps(now=NOW) == 1
        assert _escalations(acceptance)[0].payload["step_name"] == "Prawne"
        assert _told(acceptance, people) == {"owner": ["escalated"], "bartek": ["escalated"]}

    def test_a_step_paused_by_a_request_for_corrections_is_not_escalated(
        self, acceptance, people, django_capture_on_commit_callbacks
    ):
        _setup(acceptance, people, django_capture_on_commit_callbacks, Treść=DUE)
        response = _client(people["owner"]).post(
            _url(acceptance, "request-corrections/"), {"comment": "Fix the barcode"}, format="json"
        )
        assert response.status_code in (200, 201), response.data
        Notification.objects.all().delete()

        assert escalate_overdue_approval_steps(now=NOW) == 0
        assert _escalations(acceptance) == []

    def test_an_acceptance_still_in_preparation_has_nothing_to_escalate(self, acceptance, people):
        _set_worked_example(acceptance, people)
        _due(acceptance, "Treść", DUE)

        assert escalate_overdue_approval_steps(now=NOW) == 0

    def test_several_late_steps_of_one_acceptance_are_one_notification_per_person(
        self, acceptance, people, django_capture_on_commit_callbacks
    ):
        # Treść and the always-available Właściciel (the owner's own step) are both available at the start
        _setup(acceptance, people, django_capture_on_commit_callbacks, Treść=DUE, Właściciel=DUE)

        assert escalate_overdue_approval_steps(now=NOW) == 2

        assert len(_escalations(acceptance)) == 2
        owner_entries = list(Notification.objects.filter(receiver=people["owner"]))
        assert len(owner_entries) == 1
        assert owner_entries[0].data["approval"]["steps"] == ["Treść", "Właściciel"]
        assert [entry.data["approval"]["steps"] for entry in Notification.objects.filter(receiver=people["anna"])] == [
            ["Treść"]
        ]


@pytest.mark.contract
@pytest.mark.django_db
class TestOnce:
    def test_a_second_run_does_nothing(self, acceptance, people, django_capture_on_commit_callbacks):
        _setup(acceptance, people, django_capture_on_commit_callbacks, Treść=DUE)

        assert escalate_overdue_approval_steps(now=NOW) == 1
        entries = Notification.objects.count()
        later = NOW + datetime.timedelta(days=3)

        assert escalate_overdue_approval_steps(now=NOW) == 0
        assert escalate_overdue_approval_steps(now=later) == 0
        assert len(_escalations(acceptance)) == 1
        assert Notification.objects.count() == entries

    def test_a_changed_due_date_arms_it_again(self, acceptance, people, django_capture_on_commit_callbacks):
        _setup(acceptance, people, django_capture_on_commit_callbacks, Treść=DUE)
        escalate_overdue_approval_steps(now=NOW)

        # the owner moves the due date to the 5th, which has passed too: a new escalation
        _due(acceptance, "Treść", datetime.date(2026, 12, 5))
        assert escalate_overdue_approval_steps(now=NOW) == 1
        assert [event.payload["due_date"] for event in _escalations(acceptance)] == ["2026-12-03", "2026-12-05"]

        # moved to a date that is not here yet: nothing, and then it is late again on its own day
        _due(acceptance, "Treść", LATER)
        assert escalate_overdue_approval_steps(now=NOW) == 0
        assert escalate_overdue_approval_steps(now=NOW + datetime.timedelta(days=11)) == 1
        assert len(_escalations(acceptance)) == 3

    def test_a_new_version_that_makes_the_step_wait_again_arms_it_again(
        self, acceptance, people, django_capture_on_commit_callbacks
    ):
        _setup(acceptance, people, django_capture_on_commit_callbacks, Treść=DUE)
        escalate_overdue_approval_steps(now=NOW)

        with django_capture_on_commit_callbacks(execute=True):
            _add_version(acceptance, people, 2)

        assert escalate_overdue_approval_steps(now=NOW) == 1
        versions = [event.payload["version"] for event in _escalations(acceptance)]
        assert versions == [1, 2]
        assert escalate_overdue_approval_steps(now=NOW) == 0

    def test_a_step_that_keeps_its_approval_on_a_new_version_is_not_escalated(
        self, acceptance, people, django_capture_on_commit_callbacks
    ):
        _set_worked_example(acceptance, people, restart=False)
        _due(acceptance, "Treść", DUE)
        with django_capture_on_commit_callbacks(execute=True):
            _add_version(acceptance, people, 1)
        data = _read(acceptance, people["owner"])
        with django_capture_on_commit_callbacks(execute=True):
            _approve_ok(acceptance, people, data, "Treść")
        with django_capture_on_commit_callbacks(execute=True):
            _add_version(acceptance, people, 2)

        assert escalate_overdue_approval_steps(now=NOW) == 0


@pytest.mark.contract
@pytest.mark.django_db
class TestWhoIsTold:
    def test_owners_through_a_group_are_told(self, acceptance, people, workspace, django_capture_on_commit_callbacks):
        group = UserGroup.objects.create(workspace=workspace, name="Brand team", kind=GroupKind.GROUP)
        UserGroupMember.objects.create(workspace=workspace, group=group, user=people["bystander"])
        IssueGroupAssignee.objects.create(
            issue=acceptance, group=group, project=acceptance.project, workspace=workspace
        )
        _setup(acceptance, people, django_capture_on_commit_callbacks, Treść=DUE)

        escalate_overdue_approval_steps(now=NOW)

        assert _told(acceptance, people) == {"owner": ["escalated"], "anna": ["escalated"], "bystander": ["escalated"]}

    def test_the_head_of_the_department_of_the_approver_is_told_of_that_step_only(
        self, acceptance, people, workspace, django_capture_on_commit_callbacks
    ):
        # bystander leads the department of anna (Treść) and celina (Brand); darek is in another one
        _department(workspace, [people["anna"]], heads=[people["bystander"]])
        _setup(acceptance, people, django_capture_on_commit_callbacks, Treść=DUE, Właściciel=DUE)
        escalate_overdue_approval_steps(now=NOW)

        entries = list(Notification.objects.filter(receiver=people["bystander"]))
        assert len(entries) == 1
        assert entries[0].data["approval"]["steps"] == ["Treść"], "the head hears of the steps of their own people"
        assert entries[0].sender == SENDER

    def test_an_ordinary_member_of_the_department_is_not_a_head(
        self, acceptance, people, workspace, django_capture_on_commit_callbacks
    ):
        _department(workspace, [people["anna"], people["bystander"]])
        _setup(acceptance, people, django_capture_on_commit_callbacks, Treść=DUE)

        escalate_overdue_approval_steps(now=NOW)

        assert "bystander" not in _told(acceptance, people)

    def test_an_approver_in_no_department_has_no_head_to_tell(
        self, acceptance, people, workspace, django_capture_on_commit_callbacks
    ):
        # the head of a department that anna is not in hears nothing about her step
        _department(workspace, [people["bartek"]], heads=[people["bystander"]])
        _setup(acceptance, people, django_capture_on_commit_callbacks, Treść=DUE)

        escalate_overdue_approval_steps(now=NOW)

        assert _told(acceptance, people) == {"owner": ["escalated"], "anna": ["escalated"]}

    def test_a_switched_off_department_has_no_head(
        self, acceptance, people, workspace, django_capture_on_commit_callbacks
    ):
        group = _department(workspace, [people["anna"]], heads=[people["bystander"]])
        UserGroup.objects.filter(pk=group.pk).update(is_active=False)
        _setup(acceptance, people, django_capture_on_commit_callbacks, Treść=DUE)

        escalate_overdue_approval_steps(now=NOW)

        assert "bystander" not in _told(acceptance, people)

    def test_a_person_who_is_owner_approver_and_head_is_told_once(
        self, acceptance, people, workspace, django_capture_on_commit_callbacks
    ):
        _department(workspace, [people["anna"]], heads=[people["owner"]])
        _setup(acceptance, people, django_capture_on_commit_callbacks, Treść=DUE, Właściciel=DUE)

        escalate_overdue_approval_steps(now=NOW)

        assert len(Notification.objects.filter(receiver=people["owner"])) == 1

    def test_a_guest_who_cannot_see_the_work_item_is_not_told_but_one_who_approves_a_step_is(
        self, acceptance, people, workspace, django_capture_on_commit_callbacks
    ):
        # the guest leads the department of anna but takes no part in the acceptance: they cannot see it
        _department(workspace, [people["anna"]], heads=[people["guest"]])
        _setup(acceptance, people, django_capture_on_commit_callbacks, Treść=DUE)
        escalate_overdue_approval_steps(now=NOW)
        assert "guest" not in _told(acceptance, people)

        # the guest approves Brand: after it is unlocked and late they are told, as they may see the acceptance
        step = ApprovalStep.objects.get(approval__issue=acceptance, name="Brand")
        ApprovalStep.objects.filter(pk=step.pk).update(approver=people["guest"])
        data = _read(acceptance, people["owner"])
        with django_capture_on_commit_callbacks(execute=True):
            _approve_ok(acceptance, people, data, "Treść")
        _due(acceptance, "Brand", DUE)
        Notification.objects.all().delete()

        escalate_overdue_approval_steps(now=NOW)

        assert _told(acceptance, people)["guest"] == ["escalated"]

    def test_someone_who_left_the_project_is_not_told(self, acceptance, people, django_capture_on_commit_callbacks):
        _setup(acceptance, people, django_capture_on_commit_callbacks, Treść=DUE)
        ProjectMember.objects.filter(project=acceptance.project, member=people["anna"]).update(is_active=False)

        escalate_overdue_approval_steps(now=NOW)

        assert "anna" not in _told(acceptance, people)
        assert _told(acceptance, people)["owner"] == ["escalated"]

    def test_email_follows_the_preferences_and_the_inbox_entry_is_kept(
        self, acceptance, people, django_capture_on_commit_callbacks
    ):
        UserNotificationPreference.objects.filter(user=people["anna"]).update(
            property_change=False, state_change=False, issue_completed=False
        )
        UserNotificationPreference.objects.filter(user=people["owner"]).update(state_change=True)
        _setup(acceptance, people, django_capture_on_commit_callbacks, Treść=DUE)

        escalate_overdue_approval_steps(now=NOW)

        assert _told(acceptance, people) == {"owner": ["escalated"], "anna": ["escalated"]}
        assert set(EmailNotificationLog.objects.values_list("receiver_id", flat=True)) == {people["owner"].id}
        log = EmailNotificationLog.objects.get()
        assert log.entity_identifier == acceptance.id
        # the system has no user: the receiver stands in as the trigger, and the email names nobody
        assert log.triggered_by_id == people["owner"].id
        assert log.data["issue_activity"]["field"] == "approval"
        assert log.data["approval"] == {"event": "escalated", "version": 1, "steps": ["Treść"], "comment": ""}
        assert log.processed_at is None and log.sent_at is None


@pytest.mark.contract
@pytest.mark.django_db
class TestTheTimezoneOfTheProject:
    def test_the_hour_is_read_in_the_timezone_of_the_project(
        self, acceptance, people, project, django_capture_on_commit_callbacks
    ):
        type(project).objects.filter(pk=project.pk).update(timezone="America/New_York")
        _setup(acceptance, people, django_capture_on_commit_callbacks, Treść=DUE)

        # 09:30 UTC on the 4th is 04:30 in New York: not yet; 14:30 UTC is 09:30 there
        assert escalate_overdue_approval_steps(now=pytz.UTC.localize(datetime.datetime(2026, 12, 4, 9, 30))) == 0
        assert escalate_overdue_approval_steps(now=pytz.UTC.localize(datetime.datetime(2026, 12, 4, 14, 30))) == 1


@pytest.mark.contract
@pytest.mark.django_db
class TestFailuresAreContained:
    def test_one_acceptance_that_fails_does_not_stop_the_others(
        self, acceptance, people, django_capture_on_commit_callbacks
    ):
        _setup(acceptance, people, django_capture_on_commit_callbacks, Treść=DUE)

        with mock.patch("plane.bgtasks.approval_escalation_task.notify_escalations", side_effect=RuntimeError("boom")):
            with mock.patch("plane.bgtasks.approval_escalation_task.log_exception") as log:
                assert escalate_overdue_approval_steps(now=NOW) == 1

        assert log.call_count == 1
        # the history event stands; the notification is not retried (a second run finds the step escalated)
        assert len(_escalations(acceptance)) == 1
        assert escalate_overdue_approval_steps(now=NOW) == 0
