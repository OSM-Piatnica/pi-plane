# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""
SPEC-05 extensions of the acceptance (C8b) through their endpoints: the owner's answers to the items of a request for
corrections (shown to the approvers next to the next version) and withdrawal of a version sent by mistake. Who may do
what, a decided version, the history and the notifications are followed through the database, on the README worked
example of ``test_approval_app.py``.
"""

# Imported pytest fixtures are requested by parameter name, which F811 misreads as redefinition.
# ruff: noqa: F811

from unittest import mock

import pytest
from django.utils import timezone
from rest_framework import status

from plane.bgtasks.approval_notification_task import notify_approval_events
from plane.db.models import (
    ApprovalVersion,
    Document,
    DocumentAnnotation,
    DocumentAnnotationKind,
    Notification,
)
from plane.tests.contract.app.test_approval_app import (  # noqa: F401 - the fixtures of the acceptance tests
    _acceptance,
    _add_version,
    _approve_ok,
    _client,
    _group,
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


def _events(issue, user):
    return [
        entry.data["approval"]["event"]
        for entry in Notification.objects.filter(receiver=user, entity_identifier=issue.id, entity_name="issue")
    ]


def _history(issue, user):
    return [event["verb"] for event in _client(user).get(_url(issue, "events/")).data]


def _withdraw(issue, user, number):
    return _client(user).post(_url(issue, f"versions/{number}/withdraw/"), {}, format="json")


def _request_corrections(issue, user, comment="Fix the barcode"):
    return _client(user).post(_url(issue, "request-corrections/"), {"comment": comment}, format="json")


def _answer(issue, user, correction_id, answers):
    return _client(user).post(_url(issue, f"corrections/{correction_id}/answers/"), {"answers": answers}, format="json")


def _remark(issue, number, user, body="The barcode is cut off", page=1):
    document_version = ApprovalVersion.objects.get(approval__issue=issue, number=number).document_version
    return DocumentAnnotation.objects.create(
        document_version=document_version,
        page=page,
        kind=DocumentAnnotationKind.PAGE,
        body=body,
        author=user,
        project=issue.project,
        workspace=issue.workspace,
    )


def _correction_id(issue, user, number=1):
    detail = _client(user).get(_url(issue, f"versions/{number}/")).data
    return detail["correction_requests"][0]["id"]


# --- Withdrawal ----------------------------------------------------------------------------------------------------


@pytest.mark.contract
@pytest.mark.django_db
class TestWithdrawal:
    def test_the_first_version_withdrawn_takes_the_acceptance_back_to_preparation(self, acceptance, people):
        _set_worked_example(acceptance, people)
        _add_version(acceptance, people, 1)
        assert _read(acceptance, people["owner"])["status"] == "in_approval"
        assert _read(acceptance, people["owner"])["can_withdraw_version"] is True

        response = _withdraw(acceptance, people["owner"], 1)

        assert response.status_code == status.HTTP_200_OK, response.data
        data = response.data
        assert data["status"] == "preparation"
        assert data["current_version"] is None and data["latest_version"] is None
        assert data["can_withdraw_version"] is False
        assert {step["status"] for step in data["steps"]} == {"locked"}
        assert data["available_step_ids"] == []
        # the steps the version had made available lock again, and the work item goes back with them
        assert _group(acceptance.id) == "unstarted"
        for step in data["steps"]:
            assert _group(step["issue_id"]) == "unstarted"
        # the version stays in the history, marked withdrawn; the document stays in the store
        versions = _client(people["owner"]).get(_url(acceptance, "versions/")).data
        assert [(v["number"], v["is_latest"], v["withdrawn_at"] is not None) for v in versions] == [(1, False, True)]
        assert versions[0]["withdrawn_by"] == str(people["owner"].id)
        assert Document.objects.filter(issue=acceptance).exists()

    def test_withdrawing_the_second_version_makes_the_first_the_latest_again_and_numbers_go_on(
        self, acceptance, people
    ):
        _set_worked_example(acceptance, people)
        _add_version(acceptance, people, 1)
        _add_version(acceptance, people, 2)

        response = _withdraw(acceptance, people["owner"], 2)

        assert response.status_code == status.HTTP_200_OK, response.data
        assert response.data["current_version"] == 1
        assert response.data["status"] == "in_approval"
        assert _steps(response.data)["Treść"]["status"] == "available"
        versions = _client(people["owner"]).get(_url(acceptance, "versions/")).data
        assert [(v["number"], v["is_latest"]) for v in versions] == [(1, True), (2, False)]
        # the next one is numbered after every version there is, a withdrawn one included
        created = _add_version(acceptance, people, 3)
        assert created["number"] == 3
        assert _read(acceptance, people["owner"])["current_version"] == 3
        assert "version_withdrawn" in _history(acceptance, people["owner"])

    def test_a_decision_carried_from_the_version_before_is_not_a_decision_on_this_one(self, acceptance, people):
        _set_worked_example(acceptance, people, restart=False)
        _add_version(acceptance, people, 1)
        _approve_ok(acceptance, people, _read(acceptance, people["owner"]), "Treść")
        _add_version(acceptance, people, 2)

        response = _withdraw(acceptance, people["owner"], 2)

        assert response.status_code == status.HTTP_200_OK, response.data
        assert response.data["current_version"] == 1
        assert _steps(response.data)["Treść"]["status"] == "approved"

    def test_a_version_somebody_decided_on_cannot_be_withdrawn(self, acceptance, people):
        _set_worked_example(acceptance, people)
        _add_version(acceptance, people, 1)
        _approve_ok(acceptance, people, _read(acceptance, people["owner"]), "Treść")

        response = _withdraw(acceptance, people["owner"], 1)

        assert response.status_code == status.HTTP_409_CONFLICT
        assert response.data["error_code"] == "version_decided"
        assert _read(acceptance, people["owner"])["current_version"] == 1

    def test_a_version_with_a_request_for_corrections_cannot_be_withdrawn(self, acceptance, people):
        _set_worked_example(acceptance, people)
        _add_version(acceptance, people, 1)
        assert _request_corrections(acceptance, people["anna"]).status_code == status.HTTP_200_OK

        response = _withdraw(acceptance, people["owner"], 1)

        assert response.status_code == status.HTTP_409_CONFLICT
        assert response.data["error_code"] == "version_decided"
        assert _read(acceptance, people["owner"])["status"] == "corrections_requested"

    def test_only_the_latest_version_can_be_withdrawn(self, acceptance, people):
        _set_worked_example(acceptance, people)
        _add_version(acceptance, people, 1)
        _add_version(acceptance, people, 2)

        response = _withdraw(acceptance, people["owner"], 1)

        assert response.status_code == status.HTTP_409_CONFLICT
        assert response.data["error_code"] == "not_latest_version"

    def test_there_must_be_a_version(self, acceptance, people):
        response = _withdraw(acceptance, people["owner"], 1)
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data["error_code"] == "no_version"

    def test_a_project_admin_may_but_an_approver_or_a_bystander_may_not(self, session_client, acceptance, people):
        _set_worked_example(acceptance, people)
        _add_version(acceptance, people, 1)
        for name in ("anna", "bystander"):
            refused = _withdraw(acceptance, people[name], 1)
            assert refused.status_code == status.HTTP_403_FORBIDDEN, name
            assert refused.data["error_code"] == "not_allowed"
        assert _read(acceptance, people["anna"])["can_withdraw_version"] is False
        assert _read(acceptance, people["owner"])["can_withdraw_version"] is True

        response = session_client.post(_url(acceptance, "versions/1/withdraw/"), {}, format="json")

        assert response.status_code == status.HTTP_200_OK, response.data
        assert response.data["status"] == "preparation"

    def test_a_guest_who_takes_no_part_cannot_reach_it(self, acceptance, people):
        _add_version(acceptance, people, 1)
        response = _withdraw(acceptance, people["guest"], 1)
        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert _read(acceptance, people["owner"])["current_version"] == 1

    def test_the_approvers_who_were_told_are_told_of_the_withdrawal_but_not_the_person_who_did_it(
        self, acceptance, people, django_capture_on_commit_callbacks
    ):
        _set_worked_example(acceptance, people)
        with django_capture_on_commit_callbacks(execute=True):
            _add_version(acceptance, people, 1)
        Notification.objects.all().delete()

        with django_capture_on_commit_callbacks(execute=True):
            response = _withdraw(acceptance, people["owner"], 1)

        assert response.status_code == status.HTTP_200_OK, response.data
        for name in ("anna", "bartek", "celina", "darek"):
            assert _events(acceptance, people[name]) == ["version_withdrawn"], name
        for name in ("owner", "bystander", "guest"):
            assert _events(acceptance, people[name]) == [], name
        entry = Notification.objects.get(receiver=people["bartek"])
        assert entry.triggered_by_id == people["owner"].id
        assert entry.data["approval"] == {"event": "version_withdrawn", "version": 1, "steps": ["Prawne"]}

    def test_a_step_that_kept_its_approval_is_not_told(self, acceptance, people, django_capture_on_commit_callbacks):
        _set_worked_example(acceptance, people, restart=False)
        _add_version(acceptance, people, 1)
        _approve_ok(acceptance, people, _read(acceptance, people["owner"]), "Treść")
        with django_capture_on_commit_callbacks(execute=True):
            _add_version(acceptance, people, 2)
        Notification.objects.all().delete()

        with django_capture_on_commit_callbacks(execute=True):
            _withdraw(acceptance, people["owner"], 2)

        assert _events(acceptance, people["anna"]) == [], "Treść kept its approval and was never asked on version 2"
        assert _events(acceptance, people["bartek"]) == ["version_withdrawn"]


# --- Reasons and answers -------------------------------------------------------------------------------------------


def _sent_back(acceptance, people, comment="Fix the barcode", remark=False):
    """The worked example with version 1 sent back by Treść's approver, and the corrected version 2 added."""
    _set_worked_example(acceptance, people)
    _add_version(acceptance, people, 1)
    if remark:
        _remark(acceptance, 1, people["anna"])
    assert _request_corrections(acceptance, people["anna"], comment).status_code == status.HTTP_200_OK
    _add_version(acceptance, people, 2)
    return _correction_id(acceptance, people["owner"])


@pytest.mark.contract
@pytest.mark.django_db
class TestCorrectionAnswers:
    def test_the_request_lists_its_reason_and_the_remarks_that_were_open(self, acceptance, people):
        _set_worked_example(acceptance, people)
        _add_version(acceptance, people, 1)
        open_remark = _remark(acceptance, 1, people["anna"], body="Cut off")
        resolved = _remark(acceptance, 1, people["bartek"], body="Already fine", page=2)
        resolved.resolved_at = timezone.now()
        resolved.save()
        _request_corrections(acceptance, people["anna"], "Fix the barcode")
        # a remark made after the request is not one of its items
        _remark(acceptance, 1, people["celina"], body="Later")

        detail = _client(people["owner"]).get(_url(acceptance, "versions/1/")).data

        request = detail["correction_requests"][0]
        assert [(item["kind"], item["annotation_id"], item["body"], item["author"]) for item in request["items"]] == [
            ("reason", None, "Fix the barcode", str(people["anna"].id)),
            ("remark", str(open_remark.id), "Cut off", str(people["anna"].id)),
        ]
        assert request["answered_count"] == 0
        assert all(item["answer"] is None for item in request["items"])

    def test_the_owner_answers_each_item_and_the_approvers_see_it_next_to_the_new_version(self, acceptance, people):
        correction_id = _sent_back(acceptance, people, remark=True)
        remark = DocumentAnnotation.objects.get(body="The barcode is cut off")

        response = _answer(
            acceptance,
            people["owner"],
            correction_id,
            [
                {"outcome": "fixed", "text": ""},
                {"annotation_id": str(remark.id), "outcome": "explained", "text": "It is the die line"},
            ],
        )

        assert response.status_code == status.HTTP_200_OK, response.data
        assert response.data["answered_count"] == 2
        for reader in ("bartek", "anna", "owner"):
            detail = _client(people[reader]).get(_url(acceptance, "versions/2/")).data
            previous = detail["previous_corrections"]
            assert previous["version"] == 1
            items = previous["requests"][0]["items"]
            assert [(item["annotation_id"], item["answer"]["outcome"], item["answer"]["text"]) for item in items] == [
                (None, "fixed", ""),
                (str(remark.id), "explained", "It is the die line"),
            ]
            assert items[0]["answer"]["answered_by"] == str(people["owner"].id)
        # the first version has nothing before it
        assert _client(people["bartek"]).get(_url(acceptance, "versions/1/")).data["previous_corrections"] is None

    def test_an_answer_can_be_given_again_and_replaces_the_one_before(self, acceptance, people):
        correction_id = _sent_back(acceptance, people)
        assert _answer(acceptance, people["owner"], correction_id, [{"outcome": "fixed"}]).status_code == 200

        response = _answer(
            acceptance, people["owner"], correction_id, [{"outcome": "explained", "text": "Not a mistake"}]
        )

        assert response.status_code == status.HTTP_200_OK, response.data
        assert [item["answer"]["text"] for item in response.data["items"]] == ["Not a mistake"]

    def test_a_project_admin_answers_too_but_an_approver_does_not(self, session_client, acceptance, people):
        correction_id = _sent_back(acceptance, people)
        refused = _answer(acceptance, people["anna"], correction_id, [{"outcome": "fixed"}])
        assert refused.status_code == status.HTTP_403_FORBIDDEN
        assert refused.data["error_code"] == "not_allowed"

        response = session_client.post(
            _url(acceptance, f"corrections/{correction_id}/answers/"),
            {"answers": [{"outcome": "fixed"}]},
            format="json",
        )

        assert response.status_code == status.HTTP_200_OK, response.data

    def test_there_must_be_a_newer_version_to_answer_on(self, acceptance, people):
        _set_worked_example(acceptance, people)
        _add_version(acceptance, people, 1)
        _request_corrections(acceptance, people["anna"])
        correction_id = _correction_id(acceptance, people["owner"])

        response = _answer(acceptance, people["owner"], correction_id, [{"outcome": "fixed"}])

        assert response.status_code == status.HTTP_409_CONFLICT
        assert response.data["error_code"] == "request_not_current"

    def test_only_the_request_of_the_version_before_the_latest_can_be_answered(self, acceptance, people):
        correction_id = _sent_back(acceptance, people)
        _request_corrections(acceptance, people["anna"], "Again")
        _add_version(acceptance, people, 3)

        response = _answer(acceptance, people["owner"], correction_id, [{"outcome": "fixed"}])

        assert response.status_code == status.HTTP_409_CONFLICT
        assert response.data["error_code"] == "request_not_current"

    def test_an_explanation_needs_a_text_and_the_item_must_be_one_of_the_request(self, acceptance, people):
        correction_id = _sent_back(acceptance, people)
        other = _remark(acceptance, 2, people["anna"])

        cases = [
            ([{"outcome": "explained", "text": "  "}], "explanation_required", 400),
            ([{"outcome": "done"}], "invalid_outcome", 400),
            ([{"outcome": "fixed", "text": "x" * 1001}], "answer_too_long", 400),
            ([{"annotation_id": str(other.id), "outcome": "fixed"}], "unknown_item", 404),
            ([], "invalid_answers", 400),
            ([{"outcome": "fixed"}, {"outcome": "explained", "text": "twice"}], "invalid_answers", 400),
        ]
        for answers, code, http_status in cases:
            response = _answer(acceptance, people["owner"], correction_id, answers)
            assert (response.status_code, response.data["error_code"]) == (http_status, code), answers

    def test_a_request_of_another_acceptance_is_not_found(self, project, approval_type, acceptance, people):
        correction_id = _sent_back(acceptance, people)
        other = _acceptance(project, approval_type, people["owner"], name="Other")

        response = _answer(other, people["owner"], correction_id, [{"outcome": "fixed"}])

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_a_guest_who_takes_no_part_cannot_reach_it(self, acceptance, people):
        correction_id = _sent_back(acceptance, people)
        response = _answer(acceptance, people["guest"], correction_id, [{"outcome": "fixed"}])
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_the_history_records_the_answers(self, acceptance, people):
        correction_id = _sent_back(acceptance, people)
        _answer(acceptance, people["owner"], correction_id, [{"outcome": "fixed"}])

        events = _client(people["bartek"]).get(_url(acceptance, "events/")).data

        answered = [event for event in events if event["verb"] == "corrections_answered"]
        assert len(answered) == 1
        assert answered[0]["version"] == 2
        assert answered[0]["payload"] == {
            "number": 2,
            "request_version": 1,
            "count": 1,
            "fixed": 1,
            "explained": 0,
        }

    def test_the_approvers_who_need_to_decide_on_the_new_version_are_told_with_the_count(
        self, acceptance, people, django_capture_on_commit_callbacks
    ):
        correction_id = _sent_back(acceptance, people, remark=True)
        remark = DocumentAnnotation.objects.get(body="The barcode is cut off")
        Notification.objects.all().delete()

        with django_capture_on_commit_callbacks(execute=True):
            _answer(
                acceptance,
                people["owner"],
                correction_id,
                [{"outcome": "fixed"}, {"annotation_id": str(remark.id), "outcome": "fixed"}],
            )

        for name in ("anna", "bartek", "celina", "darek"):
            assert _events(acceptance, people[name]) == ["corrections_answered"], name
        for name in ("owner", "bystander", "guest"):
            assert _events(acceptance, people[name]) == [], name
        entry = Notification.objects.get(receiver=people["anna"])
        assert entry.data["approval"]["count"] == 2
        assert entry.data["approval"]["version"] == 2
        assert entry.data["issue_activity"]["new_value"] == "2"

    def test_the_answers_stay_after_the_new_version_is_withdrawn_and_a_corrected_one_is_sent(self, acceptance, people):
        correction_id = _sent_back(acceptance, people)
        assert _answer(acceptance, people["owner"], correction_id, [{"outcome": "fixed"}]).status_code == 200
        assert _withdraw(acceptance, people["owner"], 2).status_code == 200
        # nobody can answer while the corrected version is not there
        refused = _answer(acceptance, people["owner"], correction_id, [{"outcome": "fixed"}])
        assert refused.data["error_code"] == "request_not_current"

        _add_version(acceptance, people, 3)

        detail = _client(people["bartek"]).get(_url(acceptance, "versions/3/")).data
        assert detail["previous_corrections"]["version"] == 1
        assert detail["previous_corrections"]["requests"][0]["items"][0]["answer"]["outcome"] == "fixed"
