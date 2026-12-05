# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Delegation of an approval step (C8a): the rule of who may hand a step to whom, without a database."""

import pytest

from plane.utils.approval.delegation import REFUSALS, check_delegation

pytestmark = pytest.mark.unit


def check(**given):
    base = {
        "is_admin": False,
        "is_approver_or_owner": True,
        "approver_department": "rm",
        "candidate_department": "rm",
    }
    return check_delegation(**{**base, **given})


class TestCheckDelegation:
    def test_the_approver_hands_a_step_to_someone_in_the_same_department(self):
        assert check() is None

    def test_not_to_someone_in_another_department_or_without_one(self):
        assert check(candidate_department="qa") == "other_department"
        assert check(candidate_department=None) == "other_department"

    def test_an_approver_without_a_department_cannot_delegate_to_anyone(self):
        assert check(approver_department=None, candidate_department=None) == "no_department"
        assert check(approver_department=None, candidate_department="rm") == "no_department"

    def test_someone_who_is_neither_the_approver_an_owner_nor_an_admin_may_not(self):
        assert check(is_approver_or_owner=False) == "delegate_not_allowed"

    def test_a_project_admin_may_hand_a_step_to_anyone(self):
        assert check(is_admin=True, is_approver_or_owner=False, candidate_department="qa") is None
        assert check(is_admin=True, approver_department=None, candidate_department=None) is None

    def test_every_refusal_has_a_sentence(self):
        for given in (
            {"candidate_department": "qa"},
            {"approver_department": None},
            {"is_approver_or_owner": False},
        ):
            assert check(**given) in REFUSALS
