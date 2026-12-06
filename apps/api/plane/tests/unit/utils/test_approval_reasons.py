# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The pure parts of the SPEC-05 extensions (C8b), without a database: checking the answers to a request for
corrections, the steps a version asked for approval, and who hears about answers and withdrawals."""

import pytest

from plane.utils.approval.notifications import (
    CORRECTIONS_ANSWERED,
    EVENT_PRIORITY,
    VERSION_ADDED,
    VERSION_WITHDRAWN,
    direct_recipients,
    merge_events,
)
from plane.utils.approval.reasons import MAX_ANSWER_LENGTH, clean_answers
from plane.utils.approval.service import ApprovalRequestError
from plane.utils.approval.withdrawal import steps_needing_approval

pytestmark = pytest.mark.unit

REMARK = "6f1c5f0e-0f55-4a43-9d4f-3b4a1e6f0a11"
APPROVERS = {"tresc": "anna", "prawne": "bartek", "wlasciciel": "owner"}


def code_of(payload, valid=(None, REMARK)):
    with pytest.raises(ApprovalRequestError) as error:
        clean_answers(payload, set(valid))
    return error.value.code


class TestCleanAnswers:
    def test_the_reason_and_a_remark_are_answered_by_fixed_or_explained(self):
        cleaned = clean_answers(
            [
                {"outcome": "fixed"},
                {"annotation_id": REMARK, "outcome": "explained", "text": "  It is the die line  "},
            ],
            {None, REMARK},
        )
        assert cleaned == [
            {"annotation_id": None, "outcome": "fixed", "text": ""},
            {"annotation_id": REMARK, "outcome": "explained", "text": "It is the die line"},
        ]

    def test_a_fixed_item_may_come_with_a_text(self):
        assert clean_answers([{"outcome": "fixed", "text": "Done in v2"}], {None})[0]["text"] == "Done in v2"

    def test_an_explanation_needs_a_text(self):
        assert code_of([{"outcome": "explained", "text": "   "}]) == "explanation_required"
        assert code_of([{"outcome": "explained"}]) == "explanation_required"

    def test_the_outcome_is_one_of_two(self):
        assert code_of([{"outcome": "ignored"}]) == "invalid_outcome"
        assert code_of([{}]) == "invalid_outcome"

    def test_the_text_has_a_limit(self):
        assert clean_answers([{"outcome": "fixed", "text": "x" * MAX_ANSWER_LENGTH}], {None})
        assert code_of([{"outcome": "fixed", "text": "x" * (MAX_ANSWER_LENGTH + 1)}]) == "answer_too_long"

    def test_an_item_is_answered_once_and_must_be_an_item_of_the_request(self):
        assert code_of([{"outcome": "fixed"}, {"outcome": "fixed"}]) == "invalid_answers"
        assert code_of([{"annotation_id": "other", "outcome": "fixed"}]) == "unknown_item"
        assert code_of([{"outcome": "fixed"}], valid={REMARK}) == "unknown_item"

    def test_the_payload_is_a_list_of_objects(self):
        for payload in (None, [], {}, "fixed", ["fixed"]):
            assert code_of(payload) == "invalid_answers"


class TestStepsNeedingApproval:
    workflow = [{"id": "a"}, {"id": "b"}, {"id": "c"}]

    def test_every_step_when_nothing_was_carried(self):
        assert steps_needing_approval(self.workflow, []) == ["a", "b", "c"]

    def test_a_step_with_a_carried_decision_was_not_asked(self):
        assert steps_needing_approval(self.workflow, ["b"]) == ["a", "c"]

    def test_ids_may_be_uuids(self):
        import uuid

        step_id = uuid.uuid4()
        assert steps_needing_approval([{"id": str(step_id)}, {"id": "x"}], [step_id]) == ["x"]

    def test_no_workflow_asks_nobody(self):
        assert steps_needing_approval(None, []) == []


class TestRecipients:
    def test_answers_and_withdrawals_go_to_the_approvers_of_the_steps(self):
        for event in (CORRECTIONS_ANSWERED, VERSION_WITHDRAWN):
            found = direct_recipients(
                event, owner_ids={"owner"}, approver_by_step=APPROVERS, step_ids=["tresc", "prawne"]
            )
            assert found == {"anna": ["tresc"], "bartek": ["prawne"]}, event

    def test_a_step_that_was_not_asked_is_not_told(self):
        found = direct_recipients(
            VERSION_WITHDRAWN, owner_ids={"owner"}, approver_by_step=APPROVERS, step_ids=["prawne"]
        )
        assert found == {"bartek": ["prawne"]}

    def test_the_person_who_acts_is_never_told(self):
        direct = {
            VERSION_WITHDRAWN: direct_recipients(
                VERSION_WITHDRAWN, owner_ids=set(), approver_by_step=APPROVERS, step_ids=["tresc", "wlasciciel"]
            )
        }
        merged = merge_events(direct, {}, {VERSION_WITHDRAWN: ["tresc", "wlasciciel"]}, actor_id="owner")
        assert set(merged) == {"anna"}

    def test_both_events_have_a_place_in_the_priority(self):
        assert VERSION_WITHDRAWN in EVENT_PRIORITY and CORRECTIONS_ANSWERED in EVENT_PRIORITY
        assert len(set(EVENT_PRIORITY)) == len(EVENT_PRIORITY)
        assert VERSION_ADDED in EVENT_PRIORITY
