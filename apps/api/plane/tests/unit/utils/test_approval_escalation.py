# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""
Escalation of approval steps after their due date, and the table of who hears about which acceptance event by RACI
letter (C8c): the rules without a database. The task itself is in ``contract/app/test_approval_escalation_app.py``.
"""

import datetime
import json
from pathlib import Path

import pytest
import pytz

from plane.utils.approval import notifications as rules
from plane.utils.approval.escalation import (
    ESCALATION_HOUR,
    escalation_key,
    escalation_recipients,
    escalation_start,
    is_late,
)
from plane.utils.approval.notifications import (
    APPROVED,
    CORRECTIONS_REQUESTED,
    ESCALATED,
    EVENT_PRIORITY,
    RACI_EVENTS,
    STEP_APPROVED,
    STEP_UNLOCKED,
    VERSION_ADDED,
    direct_recipients,
    merge_events,
)
from plane.utils.raci_notifications import DEFAULT_MATRIX

pytestmark = pytest.mark.unit

UTC = pytz.UTC
DUE = datetime.date(2026, 12, 4)  # a Friday


def at(year, month, day, hour, minute=0, zone="UTC"):
    return pytz.timezone(zone).localize(datetime.datetime(year, month, day, hour, minute))


class TestWhenAStepIsLate:
    def test_it_is_late_from_the_chosen_hour_of_the_day_after_the_due_date(self):
        assert ESCALATION_HOUR == 9
        assert not is_late(DUE, at(2026, 12, 4, 23, 59), "UTC"), "the due date itself is still in time"
        assert not is_late(DUE, at(2026, 12, 5, 8, 59), "UTC")
        assert is_late(DUE, at(2026, 12, 5, 9, 0), "UTC")
        assert is_late(DUE, at(2026, 12, 9, 3, 0), "UTC")

    def test_no_due_date_is_never_late(self):
        assert not is_late(None, at(2030, 1, 1, 12), "UTC")

    def test_the_hour_is_the_one_of_the_timezone_of_the_project(self):
        # 08:30 UTC on the 5th is 09:30 in Warsaw (winter time): late there, not yet in UTC
        moment = at(2026, 12, 5, 8, 30)
        assert is_late(DUE, moment, "Europe/Warsaw")
        assert not is_late(DUE, moment, "UTC")
        # and 09:30 UTC is still the early morning in New York
        assert not is_late(DUE, at(2026, 12, 5, 9, 30), "America/New_York")

    def test_the_weekend_is_counted_like_any_other_day(self):
        # due on Friday: late on Saturday morning, working days are not looked at
        assert is_late(DUE, at(2026, 12, 5, 10), "UTC")

    def test_an_unknown_timezone_reads_as_utc(self):
        assert escalation_start(DUE, "Nowhere/City") == escalation_start(DUE, "UTC")
        assert escalation_start(DUE, "") == escalation_start(DUE, "UTC")

    def test_the_start_is_in_the_timezone_given(self):
        assert escalation_start(DUE, "Europe/Warsaw").utcoffset() == datetime.timedelta(hours=1)


class TestWhatOneEscalationIsKeyedBy:
    def test_the_step_the_due_date_and_the_version(self):
        assert escalation_key("s1", DUE, 2) == ("s1", "2026-12-04", 2)

    def test_a_changed_due_date_or_a_new_version_is_another_key(self):
        base = escalation_key("s1", DUE, 2)
        assert escalation_key("s1", DUE + datetime.timedelta(days=3), 2) != base
        assert escalation_key("s1", DUE, 3) != base
        assert escalation_key("s2", DUE, 2) != base

    def test_the_key_reads_the_same_from_a_stored_event(self):
        stored = {"step_id": "s1", "due_date": "2026-12-04", "version": 2}
        assert (stored["step_id"], stored["due_date"], stored["version"]) == escalation_key("s1", DUE, 2)


class TestWhoHearsOfAnEscalation:
    STEPS = [{"id": "s1", "approver": "anna"}, {"id": "s2", "approver": "bartek"}]

    def test_owners_hear_of_every_step_and_an_approver_of_their_own(self):
        found = escalation_recipients(self.STEPS, ["owner"], {})
        assert found == {"owner": ["s1", "s2"], "anna": ["s1"], "bartek": ["s2"]}

    def test_the_head_of_a_department_hears_of_the_steps_of_the_people_in_it(self):
        found = escalation_recipients(self.STEPS, ["owner"], {"anna": ["boss"]})
        assert found["boss"] == ["s1"]
        assert "boss" not in escalation_recipients(self.STEPS, ["owner"], {})

    def test_a_person_in_several_roles_hears_each_step_once(self):
        found = escalation_recipients(self.STEPS, ["anna"], {"bartek": ["anna"]})
        assert found == {"anna": ["s1", "s2"], "bartek": ["s2"]}

    def test_a_step_without_an_approver_is_for_the_owners_only(self):
        assert escalation_recipients([{"id": "s1", "approver": None}], ["owner"], {}) == {"owner": ["s1"]}

    def test_it_goes_through_the_merge_as_a_direct_event_with_no_actor(self):
        direct = {ESCALATED: escalation_recipients(self.STEPS, ["owner"], {"anna": ["boss"]})}
        merged = merge_events(direct, {}, {}, actor_id=None)
        assert merged["owner"] == (ESCALATED, rules.DIRECT, ["s1", "s2"])
        assert merged["boss"] == (ESCALATED, rules.DIRECT, ["s1"])
        assert set(merged) == {"owner", "anna", "bartek", "boss"}

    def test_the_event_has_the_lowest_priority_and_no_department_by_role(self):
        assert EVENT_PRIORITY[-1] == ESCALATED
        assert RACI_EVENTS[ESCALATED] == ()
        assert direct_recipients(ESCALATED, owner_ids={"owner"}, approver_by_step={"s1": "anna"}, step_ids=["s1"]) == {}


# --- The table of notifications by role (docs/acceptance.md) --------------------------------------------------------


def roles_of(event):
    """The RACI letters whose departments hear of an acceptance event, by the workspace matrix as it is by default."""
    found = set()
    for raci_event in RACI_EVENTS[event]:
        found |= set(DEFAULT_MATRIX[raci_event])
    return found


class TestTheTableByRaciLetter:
    """The same table is in docs/acceptance.md; a change to who is told must change both."""

    TABLE = {
        VERSION_ADDED: {"responsible", "approver"},
        STEP_UNLOCKED: set(),
        STEP_APPROVED: {"responsible", "approver", "consulted"},
        CORRECTIONS_REQUESTED: {"responsible", "approver", "consulted"},
        APPROVED: {"responsible", "approver", "consulted", "informed"},
        ESCALATED: set(),
    }

    @pytest.mark.parametrize("event", list(TABLE))
    def test_the_letters_whose_departments_are_told(self, event):
        assert roles_of(event) == self.TABLE[event]

    def test_every_event_has_a_rule_for_departments_even_if_it_is_none(self):
        # a new event that is left out of RACI_EVENTS would silently tell no department
        for event in EVENT_PRIORITY:
            assert event in RACI_EVENTS, event

    def test_every_raci_event_the_acceptance_names_is_in_the_matrix(self):
        for events in RACI_EVENTS.values():
            for event in events:
                assert event in DEFAULT_MATRIX, event

    def test_the_direct_recipients_of_each_event(self):
        owners, approvers, subscribers = {"owner"}, {"s1": "anna", "s2": "bartek"}, {"fan"}

        def told(event, step_ids=()):
            return set(
                direct_recipients(
                    event, owner_ids=owners, approver_by_step=approvers, step_ids=step_ids, subscriber_ids=subscribers
                )
            )

        assert told(VERSION_ADDED, ["s1"]) == {"anna"}
        assert told(STEP_UNLOCKED, ["s2"]) == {"bartek"}
        assert told(STEP_APPROVED, ["s1"]) == set()
        assert told(CORRECTIONS_REQUESTED) == {"owner", "anna", "bartek"}
        assert told(APPROVED) == {"owner", "anna", "bartek", "fan"}

    def test_every_event_has_an_email_text_in_every_email_locale(self):
        folder = Path(rules.__file__).resolve().parents[2] / "email_locales"
        if not folder.is_dir():
            pytest.skip("the email locales are not here")
        for path in sorted(folder.glob("*.json")):
            texts = json.loads(path.read_text(encoding="utf8")).get("approval_updates", {})
            for event in (VERSION_ADDED, STEP_UNLOCKED, STEP_APPROVED, CORRECTIONS_REQUESTED, APPROVED, ESCALATED):
                assert texts.get(event), f"{path.name}: {event}"
            # an event of the system names nobody
            assert "{actor}" not in texts[ESCALATED], path.name
            assert "{step}" in texts[ESCALATED] and "{version}" in texts[ESCALATED], path.name
