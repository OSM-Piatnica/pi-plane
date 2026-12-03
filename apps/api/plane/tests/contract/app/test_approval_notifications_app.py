# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""
Notifications for the events of an acceptance (C5), through the endpoints of C1: the actions run as the people who
do them, the task runs after the transaction commits, and the inbox entries and email logs it makes are checked.
The recipient rules themselves are pinned by ``tests/unit/utils/test_approval_notifications.py``.
"""

# Imported pytest fixtures are requested by parameter name, which F811 misreads as redefinition.
# ruff: noqa: F811

from unittest import mock

import pytest
from rest_framework import status

from plane.bgtasks.approval_notification_task import notify_approval_events
from plane.db.models import (
    EmailNotificationLog,
    GroupKind,
    IssueRaci,
    IssueSubscriber,
    Notification,
    UserGroup,
    UserGroupMember,
    UserNotificationPreference,
    WorkspaceFeature,
)
from plane.tests.contract.app.test_approval_app import (  # noqa: F401 - the fixtures of the acceptance tests
    _add_version,
    _approve,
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
from plane.utils.raci_notifications import SENDER as RACI_SENDER


@pytest.fixture(autouse=True)
def _tasks_run_in_line(db):
    """The task runs as the transaction commits; its web address cache is not under test."""
    with (
        mock.patch(
            "plane.bgtasks.approval_notification_task.notify_approval_events.delay",
            side_effect=lambda **kwargs: notify_approval_events(**kwargs),
        ),
        mock.patch("plane.bgtasks.approval_notification_task.redis_instance"),
    ):
        yield


def _entries(issue, user):
    return list(
        Notification.objects.filter(receiver=user, entity_identifier=issue.id, entity_name="issue").order_by(
            "created_at"
        )
    )


def _events(issue, user):
    return [entry.data["approval"]["event"] for entry in _entries(issue, user)]


def _everyone_told(issue, people):
    return {name: _events(issue, user) for name, user in people.items()}


def _only(told, **expected):
    """The people who were told, as ``{name: events}``, with nobody else told."""
    return {name: events for name, events in told.items() if events} == expected


def _workflow_with_version(acceptance, people, commit):
    _set_worked_example(acceptance, people)
    with commit(execute=True):
        _add_version(acceptance, people, 1)
    return _read(acceptance, people["owner"])


@pytest.mark.contract
@pytest.mark.django_db
class TestVersionAdded:
    def test_the_approvers_whose_steps_need_approval_are_told_but_not_the_person_who_added_it(
        self, acceptance, people, django_capture_on_commit_callbacks
    ):
        _workflow_with_version(acceptance, people, django_capture_on_commit_callbacks)

        told = _everyone_told(acceptance, people)

        # the owner added the version and approves Właściciel, so is told nothing; nobody else approves anything
        assert _only(
            told, anna=["version_added"], bartek=["version_added"], celina=["version_added"], darek=["version_added"]
        ), told
        entry = _entries(acceptance, people["bartek"])[0]
        assert entry.sender == SENDER
        assert entry.triggered_by_id == people["owner"].id
        assert entry.project_id == acceptance.project_id
        assert entry.data["issue"]["id"] == str(acceptance.id)
        assert entry.data["issue_activity"]["field"] == "approval"
        assert entry.data["issue_activity"]["verb"] == "version_added"
        assert entry.data["issue_activity"]["new_value"] == "1"
        assert entry.data["approval"] == {"event": "version_added", "version": 1, "steps": ["Prawne"]}

    def test_a_step_with_restart_off_that_keeps_its_approval_is_not_asked_again(
        self, acceptance, people, django_capture_on_commit_callbacks
    ):
        _set_worked_example(acceptance, people, restart=False)
        with django_capture_on_commit_callbacks(execute=True):
            _add_version(acceptance, people, 1)
        data = _read(acceptance, people["owner"])
        with django_capture_on_commit_callbacks(execute=True):
            _approve_ok(acceptance, people, data, "Treść")
        Notification.objects.all().delete()

        with django_capture_on_commit_callbacks(execute=True):
            _add_version(acceptance, people, 2)

        told = _everyone_told(acceptance, people)
        assert told["anna"] == [], "Treść keeps its approval"
        assert told["bartek"] == ["version_added"] and told["darek"] == ["version_added"]


@pytest.mark.contract
@pytest.mark.django_db
class TestStepsUnlocked:
    def test_the_approver_of_a_step_a_decision_made_available_is_told(
        self, acceptance, people, django_capture_on_commit_callbacks
    ):
        data = _workflow_with_version(acceptance, people, django_capture_on_commit_callbacks)
        Notification.objects.all().delete()

        with django_capture_on_commit_callbacks(execute=True):
            _approve_ok(acceptance, people, data, "Treść")

        told = _everyone_told(acceptance, people)
        assert _only(told, bartek=["step_unlocked"], celina=["step_unlocked"]), told
        entry = _entries(acceptance, people["celina"])[0]
        assert entry.data["approval"] == {"event": "step_unlocked", "version": 1, "steps": ["Brand"]}
        assert entry.data["issue_activity"]["new_value"] == "Brand"

    def test_a_step_that_waits_for_more_than_one_is_unlocked_by_the_last_of_them(
        self, acceptance, people, django_capture_on_commit_callbacks
    ):
        data = _workflow_with_version(acceptance, people, django_capture_on_commit_callbacks)
        with django_capture_on_commit_callbacks(execute=True):
            data = _approve_ok(acceptance, people, data, "Treść", "Prawne")
        assert _events(acceptance, people["darek"]) == ["version_added"], "Brand is still open"

        with django_capture_on_commit_callbacks(execute=True):
            _approve_ok(acceptance, people, data, "Brand")

        assert _events(acceptance, people["darek"]) == ["version_added", "step_unlocked"]


@pytest.mark.contract
@pytest.mark.django_db
class TestCorrectionsRequested:
    def _request(self, acceptance, user, comment="Fix the barcode"):
        return _client(user).post(_url(acceptance, "request-corrections/"), {"comment": comment}, format="json")

    def test_the_owner_and_every_approver_are_told(self, acceptance, people, django_capture_on_commit_callbacks):
        _workflow_with_version(acceptance, people, django_capture_on_commit_callbacks)
        Notification.objects.all().delete()

        with django_capture_on_commit_callbacks(execute=True):
            response = self._request(acceptance, people["anna"])

        assert response.status_code == status.HTTP_200_OK, response.data
        told = _everyone_told(acceptance, people)
        # Treść's approver asked, so not she; the bystander and the guest take no part
        assert _only(
            told,
            owner=["corrections_requested"],
            bartek=["corrections_requested"],
            celina=["corrections_requested"],
            darek=["corrections_requested"],
        ), told
        entry = _entries(acceptance, people["owner"])[0]
        assert entry.data["approval"]["version"] == 1
        assert entry.triggered_by_id == people["anna"].id

    def test_a_second_request_while_paused_tells_nobody(self, acceptance, people, django_capture_on_commit_callbacks):
        _workflow_with_version(acceptance, people, django_capture_on_commit_callbacks)
        with django_capture_on_commit_callbacks(execute=True):
            self._request(acceptance, people["anna"])
        before = Notification.objects.count()

        with django_capture_on_commit_callbacks(execute=True):
            response = self._request(acceptance, people["owner"])

        assert response.status_code == status.HTTP_409_CONFLICT
        assert Notification.objects.count() == before

    def test_nothing_is_sent_for_a_change_that_was_refused(
        self, acceptance, people, django_capture_on_commit_callbacks
    ):
        _workflow_with_version(acceptance, people, django_capture_on_commit_callbacks)
        Notification.objects.all().delete()

        with django_capture_on_commit_callbacks(execute=True):
            response = self._request(acceptance, people["bystander"])

        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert Notification.objects.count() == 0


@pytest.mark.contract
@pytest.mark.django_db
class TestApproved:
    def _approve_all(self, acceptance, people, commit):
        data = _workflow_with_version(acceptance, people, commit)
        with commit(execute=True):
            _approve_ok(acceptance, people, data, "Treść", "Brand", "Prawne", "Prepress", "Właściciel")

    def test_the_owner_the_approvers_and_the_subscribers_are_told_but_not_the_last_approver(
        self, acceptance, people, project, workspace, django_capture_on_commit_callbacks
    ):
        IssueSubscriber.objects.create(
            issue=acceptance, subscriber=people["bystander"], project=project, workspace=workspace
        )
        self._approve_all(acceptance, people, django_capture_on_commit_callbacks)

        told = _everyone_told(acceptance, people)

        # Właściciel was approved last, by the owner
        assert told["owner"] == []
        for name in ("anna", "bartek", "celina", "darek", "bystander"):
            assert told[name][-1] == "approved", (name, told[name])
        assert told["guest"] == []
        entry = _entries(acceptance, people["anna"])[-1]
        assert entry.data["approval"] == {"event": "approved", "version": 1, "steps": []}
        assert entry.data["issue_activity"]["new_value"] == "1"

    def test_a_person_is_told_once_for_one_action(self, acceptance, people, django_capture_on_commit_callbacks):
        data = _workflow_with_version(acceptance, people, django_capture_on_commit_callbacks)
        with django_capture_on_commit_callbacks(execute=True):
            data = _approve_ok(acceptance, people, data, "Treść", "Brand", "Prawne", "Właściciel")
        before = {name: len(_entries(acceptance, user)) for name, user in people.items()}

        with django_capture_on_commit_callbacks(execute=True):
            response = _approve(acceptance, people, data, "Prepress")

        assert response.status_code == status.HTTP_200_OK, response.data
        after = {name: len(_entries(acceptance, user)) for name, user in people.items()}
        assert {name: after[name] - before[name] for name in people} == {
            "owner": 1,
            "anna": 1,
            "bartek": 1,
            "celina": 1,
            "darek": 0,
            "bystander": 0,
            "guest": 0,
        }


@pytest.mark.contract
@pytest.mark.django_db
class TestVisibility:
    def test_a_guest_who_sees_only_their_own_work_items_hears_nothing_about_an_acceptance_they_take_no_part_in(
        self, acceptance, people, project, workspace, django_capture_on_commit_callbacks
    ):
        for name in ("guest", "bystander"):
            IssueSubscriber.objects.create(
                issue=acceptance, subscriber=people[name], project=project, workspace=workspace
            )
        UserNotificationPreference.objects.filter(user=people["guest"]).update(property_change=True)
        data = _workflow_with_version(acceptance, people, django_capture_on_commit_callbacks)
        with django_capture_on_commit_callbacks(execute=True):
            _approve_ok(acceptance, people, data, "Treść", "Brand", "Prawne", "Prepress", "Właściciel")

        assert _entries(acceptance, people["guest"]) == []
        assert not EmailNotificationLog.objects.filter(receiver=people["guest"]).exists()
        assert _events(acceptance, people["bystander"])[-1] == "approved"

    def test_a_guest_who_approves_a_step_is_told_and_can_see_the_text_of_a_request_for_corrections(
        self, acceptance, people, django_capture_on_commit_callbacks
    ):
        UserNotificationPreference.objects.filter(user=people["guest"]).update(property_change=True)
        steps = [
            {"name": "Print", "approver_id": str(people["guest"].id), "unlock_mode": "always"},
            {"name": "Owner", "approver_id": str(people["owner"].id), "unlock_mode": "always"},
        ]
        response = _client(people["owner"]).put(_url(acceptance, "workflow/"), {"steps": steps}, format="json")
        assert response.status_code == status.HTTP_200_OK, response.data
        with django_capture_on_commit_callbacks(execute=True):
            _add_version(acceptance, people, 1)
        with django_capture_on_commit_callbacks(execute=True):
            _client(people["owner"]).post(
                _url(acceptance, "request-corrections/"), {"comment": "Barcode is cut off"}, format="json"
            )

        assert _events(acceptance, people["guest"]) == ["version_added", "corrections_requested"]
        log = EmailNotificationLog.objects.filter(receiver=people["guest"]).order_by("created_at").last()
        assert log.data["approval"]["comment"] == "Barcode is cut off"

    def test_the_text_of_a_request_for_corrections_reaches_nobody_who_cannot_see_the_work_item(
        self, acceptance, people, django_capture_on_commit_callbacks
    ):
        for user in people.values():
            UserNotificationPreference.objects.filter(user=user).update(property_change=True)
        _workflow_with_version(acceptance, people, django_capture_on_commit_callbacks)
        with django_capture_on_commit_callbacks(execute=True):
            _client(people["owner"]).post(
                _url(acceptance, "request-corrections/"), {"comment": "Secret remark"}, format="json"
            )

        for name in ("guest", "bystander"):
            assert not EmailNotificationLog.objects.filter(receiver=people[name]).exists(), name
        with_text = set(
            EmailNotificationLog.objects.filter(data__approval__comment="Secret remark").values_list(
                "receiver_id", flat=True
            )
        )
        assert with_text == {people[name].id for name in ("anna", "bartek", "celina", "darek")}


@pytest.mark.contract
@pytest.mark.django_db
class TestPreferences:
    def test_email_follows_the_preferences_and_the_inbox_entry_is_kept(
        self, acceptance, people, django_capture_on_commit_callbacks
    ):
        UserNotificationPreference.objects.filter(user=people["anna"]).update(
            property_change=False, state_change=False, issue_completed=False
        )
        UserNotificationPreference.objects.filter(user=people["bartek"]).update(state_change=True)
        UserNotificationPreference.objects.filter(user=people["celina"]).update(
            property_change=False, state_change=False, issue_completed=True
        )

        _workflow_with_version(acceptance, people, django_capture_on_commit_callbacks)

        # the default is no email for updates but the final approval; the person who muted them gets none at all
        assert _events(acceptance, people["anna"]) == ["version_added"]
        emailed = set(EmailNotificationLog.objects.values_list("receiver_id", flat=True))
        assert emailed == {people["bartek"].id}
        log = EmailNotificationLog.objects.get(receiver=people["bartek"])
        assert log.entity_identifier == acceptance.id
        assert log.triggered_by_id == people["owner"].id
        assert log.data["issue_activity"]["field"] == "approval"
        assert log.data["approval"]["event"] == "version_added"
        assert log.processed_at is None and log.sent_at is None

    def test_the_final_approval_is_also_emailed_to_whoever_asked_for_completed_work_items(
        self, acceptance, people, django_capture_on_commit_callbacks
    ):
        data = _workflow_with_version(acceptance, people, django_capture_on_commit_callbacks)
        with django_capture_on_commit_callbacks(execute=True):
            _approve_ok(acceptance, people, data, "Treść", "Brand", "Prawne", "Prepress", "Właściciel")

        # issue_completed is on by default
        events = {(log.receiver_id, log.data["approval"]["event"]) for log in EmailNotificationLog.objects.all()}
        assert events == {(people[name].id, "approved") for name in ("anna", "bartek", "celina", "darek")}


@pytest.mark.contract
@pytest.mark.django_db
class TestRaciDepartments:
    def _department(self, workspace, acceptance, person, role):
        WorkspaceFeature.objects.create(workspace=workspace, key="raci", is_enabled=True)
        project = acceptance.project
        project.is_raci_enabled = True
        project.save()
        group = UserGroup.objects.create(
            workspace=workspace, name="Packaging", code="PK", kind=GroupKind.DEPARTMENT, is_active=True
        )
        UserGroupMember.objects.create(workspace=workspace, group=group, user=person)
        IssueRaci.objects.create(issue=acceptance, group=group, role=role, project=project, workspace=workspace)

    def test_departments_hear_the_events_the_matrix_gives_their_role(
        self, acceptance, people, workspace, django_capture_on_commit_callbacks
    ):
        self._department(workspace, acceptance, people["bystander"], "responsible")

        data = _workflow_with_version(acceptance, people, django_capture_on_commit_callbacks)
        with django_capture_on_commit_callbacks(execute=True):
            _approve_ok(acceptance, people, data, "Treść")

        # Responsible: approval requested (new version) and decided (a step approved), as in the defaults
        entries = _entries(acceptance, people["bystander"])
        assert [entry.data["approval"]["event"] for entry in entries] == ["version_added", "step_approved"]
        assert {entry.sender for entry in entries} == {RACI_SENDER}

    def test_a_person_who_is_an_approver_and_in_a_department_is_told_once_as_the_approver(
        self, acceptance, people, workspace, django_capture_on_commit_callbacks
    ):
        self._department(workspace, acceptance, people["bartek"], "responsible")

        _workflow_with_version(acceptance, people, django_capture_on_commit_callbacks)

        entries = _entries(acceptance, people["bartek"])
        assert [(entry.data["approval"]["event"], entry.sender) for entry in entries] == [("version_added", SENDER)]

    def test_a_department_member_who_cannot_see_the_work_item_is_not_told(
        self, acceptance, people, workspace, django_capture_on_commit_callbacks
    ):
        self._department(workspace, acceptance, people["guest"], "responsible")

        _workflow_with_version(acceptance, people, django_capture_on_commit_callbacks)

        assert _entries(acceptance, people["guest"]) == []
