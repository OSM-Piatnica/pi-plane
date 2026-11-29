# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Date modes (SPEC-03): which timeline rules only warn because they compare an estimated finish.

2 November 2026 is a Monday; the projects of these work items have no weekend unless a test says otherwise.
"""

from datetime import date
from types import SimpleNamespace

import pytest

from plane.utils.issue_timeline_relation_validation import RelationWarnings, _is_satisfied
from plane.utils.work_item_date_modes import (
    DATE_MODE_BOTH,
    DATE_MODE_DEADLINE_KNOWN,
    DATE_MODE_START_KNOWN,
    RELATION_DATE_ESTIMATE_WARNING,
    compares_estimate,
    date_mode_of,
    estimated_fields,
)

MON, TUE, WED, THU, FRI = (date(2026, 11, day) for day in range(2, 7))


def issue(id, sequence_id, start=None, finish=None, mode=DATE_MODE_BOTH):
    return SimpleNamespace(
        id=id,
        sequence_id=sequence_id,
        project=SimpleNamespace(identifier="DEMO", weekend_days=[]),
        start_date=start,
        finish_date=finish,
        date_mode=mode,
    )


def dates(item):
    return {"start_date": item.start_date, "finish_date": item.finish_date}


@pytest.mark.unit
class TestEstimatedFields:
    def test_only_start_known_has_an_estimated_finish(self):
        assert estimated_fields(DATE_MODE_START_KNOWN) == {"finish_date"}
        assert estimated_fields(DATE_MODE_BOTH) == frozenset()
        # the start and finish of deadline_known are estimates too, but predecessors still push them (see the module)
        assert estimated_fields(DATE_MODE_DEADLINE_KNOWN) == frozenset()

    def test_an_unknown_or_missing_mode_reads_as_both(self):
        assert date_mode_of(SimpleNamespace()) == DATE_MODE_BOTH
        assert date_mode_of(SimpleNamespace(date_mode="sometimes")) == DATE_MODE_BOTH
        assert date_mode_of(SimpleNamespace(date_mode=DATE_MODE_BOTH), DATE_MODE_START_KNOWN) == DATE_MODE_START_KNOWN


@pytest.mark.unit
class TestComparesEstimate:
    @pytest.mark.parametrize(
        "relation_type, issue_mode, related_mode, expected",
        [
            # the blocker's finish is an estimate
            ("blocked_by", DATE_MODE_BOTH, DATE_MODE_START_KNOWN, True),
            # the blocked work item's start is firm in start_known
            ("blocked_by", DATE_MODE_START_KNOWN, DATE_MODE_BOTH, False),
            ("blocking", DATE_MODE_START_KNOWN, DATE_MODE_BOTH, True),
            ("blocking", DATE_MODE_BOTH, DATE_MODE_START_KNOWN, False),
            # start-to-start compares two firm starts
            ("start_before", DATE_MODE_START_KNOWN, DATE_MODE_START_KNOWN, False),
            ("start_after", DATE_MODE_START_KNOWN, DATE_MODE_START_KNOWN, False),
            # finish-to-finish: either estimated finish
            ("finish_after", DATE_MODE_START_KNOWN, DATE_MODE_BOTH, True),
            ("finish_before", DATE_MODE_BOTH, DATE_MODE_START_KNOWN, True),
            ("start_before_finish", DATE_MODE_BOTH, DATE_MODE_START_KNOWN, True),
            ("start_before_finish", DATE_MODE_START_KNOWN, DATE_MODE_BOTH, False),
            ("finish_after_start", DATE_MODE_START_KNOWN, DATE_MODE_BOTH, True),
            # nothing is an estimate for both and deadline_known
            ("finish_after", DATE_MODE_DEADLINE_KNOWN, DATE_MODE_BOTH, False),
            ("blocked_by", DATE_MODE_BOTH, DATE_MODE_BOTH, False),
            ("relates_to", DATE_MODE_START_KNOWN, DATE_MODE_START_KNOWN, False),
        ],
    )
    def test_the_rule_compares_an_estimate(self, relation_type, issue_mode, related_mode, expected):
        assert compares_estimate(relation_type, issue_mode, related_mode) is expected


@pytest.mark.unit
class TestBrokenRules:
    def test_a_finish_estimate_past_the_successors_start_warns_instead_of_failing(self):
        # A waits on a supplier from Monday, estimated until Wednesday; B is blocked by it and starts on Tuesday
        a = issue("a", 1, MON, WED, DATE_MODE_START_KNOWN)
        b = issue("b", 2, TUE, FRI)
        warnings = RelationWarnings()

        assert _is_satisfied("blocked_by", b, dates(b), a, dates(a), 0, warnings=warnings) is True
        assert warnings.payload() == [
            {
                "warning": warnings.payload()[0]["warning"],
                "warning_code": RELATION_DATE_ESTIMATE_WARNING,
                "relation_type": "blocked_by",
                "issue_ref": "DEMO-2",
                "related_ref": "DEMO-1",
                "lag_days": 0,
            }
        ]

    def test_the_same_dates_in_mode_both_still_fail(self):
        a = issue("a", 1, MON, WED)
        b = issue("b", 2, TUE, FRI)
        warnings = RelationWarnings()
        assert _is_satisfied("blocked_by", b, dates(b), a, dates(a), 0, warnings=warnings) is False
        assert warnings.payload() == []

    def test_a_mode_the_request_changes_to_counts(self):
        a = issue("a", 1, MON, WED)
        b = issue("b", 2, TUE, FRI)
        assert _is_satisfied("blocked_by", b, dates(b), a, dates(a), 0, modes={"a": DATE_MODE_START_KNOWN}) is True
        assert _is_satisfied("blocked_by", b, dates(b), a, dates(a), 0, modes={"b": DATE_MODE_START_KNOWN}) is False

    def test_a_firm_start_still_fails(self):
        # B is start_known: its start is firm, so starting before its blocker ends is refused
        a = issue("a", 1, MON, WED)
        b = issue("b", 2, TUE, FRI, DATE_MODE_START_KNOWN)
        assert _is_satisfied("blocked_by", b, dates(b), a, dates(a), 0) is False

    def test_a_rule_seen_from_both_work_items_warns_once(self):
        a = issue("a", 1, MON, WED, DATE_MODE_START_KNOWN)
        b = issue("b", 2, TUE, FRI)
        warnings = RelationWarnings()
        _is_satisfied("blocked_by", b, dates(b), a, dates(a), 0, warnings=warnings)
        _is_satisfied("blocking", a, dates(a), b, dates(b), 0, warnings=warnings)
        assert len(warnings.payload()) == 1
