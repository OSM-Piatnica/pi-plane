# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The parts of the Approvals app list (C6) that need no database: the parameters, the search and the step status."""

import datetime
import uuid

import pytest

from plane.utils.approval.listing import (
    DEFAULT_LIMIT,
    MAX_LIMIT,
    MAX_SEARCH_LENGTH,
    STAGE_ORDER,
    STAGES,
    ListingError,
    clamp_limit,
    clamp_offset,
    parse_filters,
    parse_search,
    step_status,
)

ID = "0d6f7a4e-1c2b-4e0a-9d49-6f1b9f0d3a11"


@pytest.mark.unit
class TestPaging:
    @pytest.mark.parametrize(
        "raw, expected",
        [(None, DEFAULT_LIMIT), ("", DEFAULT_LIMIT), ("many", DEFAULT_LIMIT), ("0", 1), ("-5", 1), ("25", 25)],
    )
    def test_the_limit_is_read_and_kept_in_bounds(self, raw, expected):
        assert clamp_limit(raw) == expected

    def test_the_limit_has_a_ceiling(self):
        assert clamp_limit(str(MAX_LIMIT + 1)) == MAX_LIMIT

    @pytest.mark.parametrize("raw, expected", [(None, 0), ("", 0), ("x", 0), ("-4", 0), ("0", 0), ("30", 30)])
    def test_the_offset_is_never_negative(self, raw, expected):
        assert clamp_offset(raw) == expected


@pytest.mark.unit
class TestSearch:
    def test_text_is_trimmed_and_cut(self):
        text, key = parse_search("  label  ")
        assert (text, key) == ("label", None)
        assert len(parse_search("x" * 500)[0]) == MAX_SEARCH_LENGTH

    @pytest.mark.parametrize(
        "raw, key",
        [("ACC-12", ("ACC", 12)), ("acc-7", ("ACC", 7)), (" pkg-1 ", ("PKG", 1))],
    )
    def test_a_work_item_key_is_recognised(self, raw, key):
        assert parse_search(raw)[1] == key

    @pytest.mark.parametrize("raw", ["ACC-", "ACC 12", "Label-2-b", "my label-1", "-12", "", None])
    def test_other_text_is_not_a_key(self, raw):
        assert parse_search(raw)[1] is None


@pytest.mark.unit
class TestFilters:
    def test_defaults(self):
        filters = parse_filters({})

        assert filters == {"section": "all", "order_by": "due", "stages": [], "overdue": False}

    def test_every_filter(self):
        filters = parse_filters(
            {
                "section": "waiting",
                "stage": "in_approval,corrections_requested,in_approval",
                "owner": ID,
                "approver": ID,
                "project": ID,
                "due_from": "2027-06-01",
                "due_to": "2027-06-30",
                "overdue": "true",
                "search": " ACC-3 ",
                "order_by": "-updated",
            }
        )

        assert filters["section"] == "waiting"
        assert filters["stages"] == ["in_approval", "corrections_requested"]
        assert filters["owner"] == filters["approver"] == filters["project"] == uuid.UUID(ID)
        assert filters["due_from"] == datetime.date(2027, 6, 1)
        assert filters["due_to"] == datetime.date(2027, 6, 30)
        assert filters["overdue"] is True
        assert filters["search"] == "ACC-3"
        assert filters["order_by"] == "-updated"

    def test_empty_values_are_left_out(self):
        filters = parse_filters({"stage": "", "owner": "  ", "search": " ", "due_from": ""})

        assert filters == {"section": "all", "order_by": "due", "stages": [], "overdue": False}

    @pytest.mark.parametrize("value", ["1", "TRUE", "true"])
    def test_overdue_accepts_the_usual_spellings(self, value):
        assert parse_filters({"overdue": value})["overdue"] is True

    @pytest.mark.parametrize("value", ["0", "false", "yes", "no"])
    def test_other_overdue_values_are_off(self, value):
        assert parse_filters({"overdue": value})["overdue"] is False

    @pytest.mark.parametrize(
        "params, code",
        [
            ({"section": "sent"}, "invalid_section"),
            ({"order_by": "random"}, "invalid_order_by"),
            ({"stage": "approved,done"}, "invalid_stage"),
            ({"owner": "me"}, "invalid_owner"),
            ({"approver": "123"}, "invalid_approver"),
            ({"project": "x"}, "invalid_project"),
            ({"due_from": "June"}, "invalid_due_from"),
            ({"due_to": "2027-13-01"}, "invalid_due_to"),
            ({"due_from": "2027-07-01", "due_to": "2027-06-01"}, "invalid_due_range"),
        ],
    )
    def test_an_unusable_filter_is_named(self, params, code):
        with pytest.raises(ListingError) as error:
            parse_filters(params)

        assert error.value.code == code


@pytest.mark.unit
class TestStatusesAndStages:
    @pytest.mark.parametrize(
        "group, expected",
        [
            ("completed", "approved"),
            ("started", "available"),
            ("unstarted", "waiting"),
            ("backlog", "waiting"),
            ("cancelled", "waiting"),
            (None, "waiting"),
        ],
    )
    def test_step_status_follows_the_state_group_of_the_sub_item(self, group, expected):
        assert step_status(group) == expected

    def test_the_columns_are_the_four_statuses_in_the_order_of_their_life(self):
        assert STAGE_ORDER == ("preparation", "in_approval", "corrections_requested", "approved")
        assert set(STAGE_ORDER) == set(STAGES)
