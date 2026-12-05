# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Approvers suggested from RACI (C8a): the ranking and filtering, without a database."""

import pytest

from plane.utils.approval.suggestions import rank_suggestions

pytestmark = pytest.mark.unit

MEMBER, GUEST = 15, 5


def person(user_id, name=None, department=1, order=0, role=MEMBER, **extra):
    return {
        "id": user_id,
        "name": name if name is not None else user_id,
        "department_id": department,
        "department_order": order,
        "role": role,
        "is_member": True,
        "is_active": True,
        "is_bot": False,
        **extra,
    }


def ids(ranked):
    return [entry["id"] for entry in ranked]


class TestFiltering:
    def test_only_active_project_members_are_suggested(self):
        ranked = rank_suggestions([person("a"), person("b", is_member=False), person("c")])

        assert ids(ranked) == ["a", "c"]

    def test_inactive_people_and_bots_are_left_out(self):
        ranked = rank_suggestions([person("a", is_active=False), person("b", is_bot=True), person("c")])

        assert ids(ranked) == ["c"]

    def test_guests_who_are_members_may_be_approvers(self):
        ranked = rank_suggestions([person("g", role=GUEST)])

        assert ids(ranked) == ["g"]
        assert ranked[0]["is_guest"] is True

    def test_a_person_is_listed_once(self):
        ranked = rank_suggestions([person("a", department=1), person("a", department=2)])

        assert ids(ranked) == ["a"]
        assert ranked[0]["department_id"] == "1"

    def test_nothing_in_nothing_out(self):
        assert rank_suggestions([]) == []


class TestOrder:
    def test_the_department_list_order_comes_first(self):
        ranked = rank_suggestions([person("z", department=2, order=1), person("a", department=1, order=0)])

        assert ids(ranked) == ["a", "z"]

    def test_members_come_before_guests_and_then_by_name(self):
        ranked = rank_suggestions(
            [
                person("g", "Adam", role=GUEST),
                person("b", "bartek"),
                person("a", "Anna"),
            ]
        )

        assert ids(ranked) == ["a", "b", "g"]

    def test_people_who_already_approve_a_step_come_last_but_stay(self):
        ranked = rank_suggestions([person("a"), person("b"), person("c")], current_approver_ids=["a"])

        assert ids(ranked) == ["b", "c", "a"]
        assert [entry["already_approver"] for entry in ranked] == [False, False, True]

    def test_ids_may_be_given_as_other_types(self):
        ranked = rank_suggestions([person(2), person(1)], current_approver_ids=[2])

        assert ids(ranked) == ["1", "2"]
