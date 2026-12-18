# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The part of the acceptance workflow of a work item template that needs no database."""

import datetime

import pytest

from plane.utils.approval.service import ApprovalRequestError
from plane.utils.approval.template_workflow import creation_workflow_payload

TODAY = datetime.date(2026, 12, 18)


@pytest.mark.unit
class TestCreationWorkflowPayload:
    def test_due_offset_counts_from_the_day_of_creation(self):
        payload = creation_workflow_payload(
            [
                {"key": "a", "name": "Technolog", "approver_id": "u1", "due_offset_days": 3},
                {"key": "b", "name": "Jakość", "approver_id": "u2", "due_offset_days": 0},
                {"key": "c", "name": "Dyrektor", "approver_id": "u3"},
            ],
            TODAY,
        )
        assert [step["due_date"] for step in payload] == ["2026-12-21", "2026-12-18", None]

    def test_unlock_mode_and_restart_have_defaults(self):
        (step,) = creation_workflow_payload([{"key": "a", "name": "A", "approver_id": "u1"}], TODAY)
        assert step["unlock_mode"] == "sequential"
        assert step["restart_on_new_version"] is True
        assert step["depends_on"] == []

    @pytest.mark.parametrize("offset", [-1, 3651, 1.5, "3", True])
    def test_an_offset_is_a_whole_number_of_days(self, offset):
        with pytest.raises(ApprovalRequestError) as error:
            creation_workflow_payload(
                [{"key": "a", "name": "A", "approver_id": "u1", "due_offset_days": offset}], TODAY
            )
        assert error.value.code == "invalid_due_date"

    @pytest.mark.parametrize("entries", [None, {}, ["step"]])
    def test_a_workflow_is_a_list_of_objects(self, entries):
        with pytest.raises(ApprovalRequestError) as error:
            creation_workflow_payload(entries, TODAY)
        assert error.value.code == "invalid_workflow"
