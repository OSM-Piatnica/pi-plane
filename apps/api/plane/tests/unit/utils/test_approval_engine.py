# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""
The acceptance engine (C1), a port of ``dist/workflow.js`` of Studio opakowań v5, held to every rule of the README
sections "Workflow akceptacji" and "Równoległe i zawsze dostępne akceptacje". No database.
"""

import itertools

import pytest

from plane.utils.approval import engine
from plane.utils.approval.engine import WorkflowError

pytestmark = pytest.mark.unit


def step(step_id, approver=None, *, name=None, mode="sequential", depends_on=(), restart=True, due=None):
    return {
        "id": step_id,
        "name": name or step_id,
        "approver": approver or f"user-{step_id}",
        "due": due,
        "restart": restart,
        "mode": mode,
        "depends_on": list(depends_on),
    }


def ids(steps):
    return [s["id"] for s in steps]


def approve(version, *step_ids, date="2026-11-29T10:00:00+00:00"):
    for step_id in step_ids:
        engine.approve_next(version, step_id, date)


def project_with(steps, *versions):
    return {"workflow": engine.snapshot(steps), "versions": list(versions)}


def worked_example(restart=True):
    """README: Treść from the start; Prawne and Brand need Treść; Prepress needs both; Właściciel always."""
    return [
        step("tresc", mode="custom", restart=restart),
        step("prawne", mode="custom", depends_on=["tresc"], restart=restart),
        step("brand", mode="custom", depends_on=["tresc"], restart=restart),
        step("prepress", mode="custom", depends_on=["prawne", "brand"], restart=restart),
        step("wlasciciel", mode="always", restart=restart),
    ]


class TestDefaultsAndSnapshot:
    def test_a_new_acceptance_has_one_sequential_step_of_the_owner_restarted_by_a_new_version(self):
        counter = itertools.count(1)
        workflow = engine.default_workflow("owner", "2026-12-01", lambda: f"s{next(counter)}")
        assert workflow == [
            {
                "id": "s1",
                "name": "Akceptacja projektu",
                "approver": "owner",
                "due": "2026-12-01",
                "restart": True,
                "mode": "sequential",
                "depends_on": [],
            }
        ]

    def test_snapshot_fills_in_the_mode_and_copies_the_conditions(self):
        original = [{"id": "a", "name": "A", "approver": "u", "restart": True, "depends_on": ["x"]}]
        copy = engine.snapshot(original)
        assert copy[0]["mode"] == "sequential"
        copy[0]["depends_on"].append("y")
        assert original[0]["depends_on"] == ["x"]


class TestPrerequisites:
    def test_sequential_waits_for_every_earlier_step(self):
        steps = [step("a"), step("b"), step("c")]
        assert engine.prerequisites(steps, steps[0]) == []
        assert engine.prerequisites(steps, steps[2]) == ["a", "b"]

    def test_custom_waits_for_the_chosen_steps_only(self):
        steps = [step("a"), step("b"), step("c", mode="custom", depends_on=["a"])]
        assert engine.prerequisites(steps, steps[2]) == ["a"]

    def test_custom_without_conditions_and_always_wait_for_nothing(self):
        steps = [step("a"), step("b", mode="custom"), step("c", mode="always")]
        assert engine.prerequisites(steps, steps[1]) == []
        assert engine.prerequisites(steps, steps[2]) == []

    def test_a_step_without_a_mode_is_sequential(self):
        steps = [step("a"), {"id": "b", "name": "b", "approver": "u", "restart": True}]
        assert engine.prerequisites(steps, steps[1]) == ["a"]


class TestValidation:
    def test_at_least_one_step_must_remain(self):
        with pytest.raises(WorkflowError) as raised:
            engine.validate_workflow([])
        assert raised.value.code == "empty_workflow"

    def test_steps_need_different_ids(self):
        with pytest.raises(WorkflowError) as raised:
            engine.validate_workflow([step("a"), step("a")])
        assert raised.value.code == "duplicate_step"

    def test_an_unknown_unlock_mode_is_refused(self):
        with pytest.raises(WorkflowError) as raised:
            engine.validate_workflow([step("a", mode="sometimes")])
        assert raised.value.code == "invalid_unlock_mode"

    def test_a_condition_on_a_removed_step_is_refused(self):
        with pytest.raises(WorkflowError) as raised:
            engine.validate_workflow([step("a"), step("b", mode="custom", depends_on=["gone"])])
        assert raised.value.code == "missing_dependency"

    def test_a_step_cannot_depend_on_itself(self):
        with pytest.raises(WorkflowError) as raised:
            engine.validate_workflow([step("a", mode="custom", depends_on=["a"])])
        assert raised.value.code == "self_dependency"

    def test_a_cycle_is_refused(self):
        steps = [
            step("a", mode="custom", depends_on=["c"]),
            step("b", mode="custom", depends_on=["a"]),
            step("c", mode="custom", depends_on=["b"]),
        ]
        with pytest.raises(WorkflowError) as raised:
            engine.validate_workflow(steps)
        assert raised.value.code == "cycle"

    def test_a_cycle_through_a_sequential_step_is_refused(self):
        # "b" is after "a" in order; "a" waiting for "b" closes the loop
        with pytest.raises(WorkflowError) as raised:
            engine.validate_workflow([step("a", mode="custom", depends_on=["b"]), step("b")])
        assert raised.value.code == "cycle"

    def test_a_step_others_depend_on_cannot_be_removed_until_the_dependencies_are(self):
        steps = worked_example()
        without_tresc = [s for s in steps if s["id"] != "tresc"]
        with pytest.raises(WorkflowError) as raised:
            engine.validate_workflow(without_tresc)
        assert raised.value.code == "missing_dependency"
        cleared = [
            {**s, "depends_on": [d for d in s["depends_on"] if d != "tresc"]} if s["id"] in ("prawne", "brand") else s
            for s in without_tresc
        ]
        assert engine.validate_workflow(cleared) is True

    def test_the_worked_example_is_valid(self):
        assert engine.validate_workflow(worked_example()) is True


class TestSequentialApproval:
    def test_only_the_first_step_is_available_and_each_unlocks_the_next(self):
        version = engine.start_version([step("a"), step("b"), step("c")], None, 1)
        assert ids(engine.available_approvals(version)) == ["a"]
        assert engine.next_approval(version)["id"] == "a"
        approve(version, "a")
        assert ids(engine.available_approvals(version)) == ["b"]
        approve(version, "b")
        assert ids(engine.available_approvals(version)) == ["c"]

    def test_conditions_are_checked_again_when_the_decision_is_saved(self):
        version = engine.start_version([step("a"), step("b")], None, 1)
        with pytest.raises(WorkflowError) as raised:
            approve(version, "b")
        assert raised.value.code == "step_not_available"
        assert version["approvals"] == []

    def test_a_step_cannot_be_approved_twice(self):
        version = engine.start_version([step("a"), step("b")], None, 1)
        approve(version, "a")
        with pytest.raises(WorkflowError):
            approve(version, "a")

    def test_every_step_is_required_and_the_last_approves_the_version(self):
        version = engine.start_version([step("a", "anna"), step("b", "bartek")], None, 1)
        approve(version, "a", date="d1")
        assert version["approved"] is False and not engine.is_complete(version)
        approve(version, "b", date="d2")
        assert version["approved"] is True and engine.is_complete(version)
        assert version["approved_at"] == "d2" and version["approved_by"] == "bartek"
        assert engine.available_approvals(version) == []

    def test_the_decision_is_given_in_the_name_of_the_approver_on_this_version(self):
        version = engine.start_version([step("a", "anna")], None, 3)
        approve(version, "a", date="d")
        assert version["approvals"] == [
            {
                "step_id": "a",
                "author": "anna",
                "date": "d",
                "source_version": 3,
                "carried": False,
                "carried_from_version": None,
            }
        ]

    def test_a_version_without_steps_is_never_complete(self):
        assert engine.is_complete({"workflow": [], "approvals": []}) is False


class TestParallelAndAlwaysAvailable:
    def test_worked_example(self):
        version = engine.start_version(worked_example(), None, 1)
        # Treść from the start, Właściciel always
        assert ids(engine.available_approvals(version)) == ["tresc", "wlasciciel"]
        approve(version, "tresc")
        # Prawne and Brand unlock together
        assert ids(engine.available_approvals(version)) == ["prawne", "brand", "wlasciciel"]
        # in any order: Brand first
        approve(version, "brand")
        assert ids(engine.available_approvals(version)) == ["prawne", "wlasciciel"]
        with pytest.raises(WorkflowError):
            approve(version, "prepress")
        approve(version, "prawne")
        # Prepress unlocks after both
        assert ids(engine.available_approvals(version)) == ["prepress", "wlasciciel"]
        approve(version, "prepress")
        assert version["approved"] is False, "the always-available step is still required"
        approve(version, "wlasciciel")
        assert version["approved"] is True

    def test_worked_example_the_other_order(self):
        version = engine.start_version(worked_example(), None, 1)
        approve(version, "wlasciciel", "tresc", "prawne", "brand", "prepress")
        assert version["approved"] is True

    def test_always_available_can_be_approved_first(self):
        version = engine.start_version([step("a"), step("b"), step("owner", mode="always")], None, 1)
        approve(version, "owner")
        assert ids(engine.available_approvals(version)) == ["a"]
        assert version["approved"] is False

    def test_custom_without_conditions_is_available_from_the_start(self):
        version = engine.start_version([step("a"), step("b"), step("c", mode="custom")], None, 1)
        assert ids(engine.available_approvals(version)) == ["a", "c"]

    def test_custom_needs_every_chosen_step(self):
        steps = [step("a", mode="custom"), step("b", mode="custom"), step("c", mode="custom", depends_on=["a", "b"])]
        version = engine.start_version(steps, None, 1)
        approve(version, "a")
        assert "c" not in ids(engine.available_approvals(version))
        approve(version, "b")
        assert ids(engine.available_approvals(version)) == ["c"]

    def test_a_sequential_step_after_parallel_ones_waits_for_all_earlier_steps(self):
        steps = [step("a", mode="custom"), step("b", mode="always"), step("c")]
        version = engine.start_version(steps, None, 1)
        approve(version, "a")
        assert ids(engine.available_approvals(version)) == ["b"]
        approve(version, "b")
        assert ids(engine.available_approvals(version)) == ["c"]

    def test_an_always_available_step_keeps_the_restart_rule(self):
        steps = [step("a"), step("owner", mode="always", restart=False)]
        v1 = engine.start_version(steps, None, 1)
        approve(v1, "owner")
        v2 = engine.start_version(steps, v1, 2)
        assert [a["step_id"] for a in v2["approvals"]] == ["owner"]
        restarted = [step("a"), step("owner", mode="always", restart=True)]
        v2b = engine.start_version(restarted, v1, 2)
        assert v2b["approvals"] == []


class TestCorrections:
    def test_corrections_pause_every_approval_until_a_new_version(self):
        steps = worked_example()
        v1 = engine.start_version(steps, None, 1)
        project = project_with(steps, v1)
        engine.request_corrections(project, v1)
        assert v1["review_blocked"] is True
        assert engine.available_approvals(v1) == [], "always-available steps pause too"
        assert engine.status_of(project) == engine.CORRECTIONS_REQUESTED
        with pytest.raises(WorkflowError) as raised:
            approve(v1, "wlasciciel")
        assert raised.value.code == "review_blocked"
        v2 = engine.start_version(steps, v1, 2)
        project["versions"].append(v2)
        assert v2["review_blocked"] is False
        assert ids(engine.available_approvals(v2)) == ["tresc", "wlasciciel"]
        assert engine.status_of(project) == engine.IN_APPROVAL

    def test_only_on_the_latest_version(self):
        steps = [step("a")]
        v1 = engine.start_version(steps, None, 1)
        v2 = engine.start_version(steps, v1, 2)
        project = project_with(steps, v1, v2)
        with pytest.raises(WorkflowError) as raised:
            engine.request_corrections(project, v1)
        assert raised.value.code == "not_latest_version"

    def test_not_twice(self):
        steps = [step("a")]
        v1 = engine.start_version(steps, None, 1)
        project = project_with(steps, v1)
        engine.request_corrections(project, v1)
        with pytest.raises(WorkflowError):
            engine.request_corrections(project, v1)

    def test_a_decision_given_before_corrections_is_carried_when_the_step_does_not_restart(self):
        steps = [step("a", restart=False), step("b")]
        v1 = engine.start_version(steps, None, 1)
        approve(v1, "a")
        engine.request_corrections(project_with(steps, v1), v1)
        v2 = engine.start_version(steps, v1, 2)
        assert [a["step_id"] for a in v2["approvals"]] == ["a"]
        assert ids(engine.available_approvals(v2)) == ["b"]


class TestNewVersionCarry:
    def test_steps_restart_by_default(self):
        steps = [step("a"), step("b")]
        v1 = engine.start_version(steps, None, 1)
        approve(v1, "a", "b")
        v2 = engine.start_version(steps, v1, 2)
        assert v2["approvals"] == [] and v2["approved"] is False
        # v1 keeps its own decisions
        assert v1["approved"] is True and len(v1["approvals"]) == 2

    def test_a_finished_step_with_restart_off_is_carried_with_author_date_and_source(self):
        steps = [step("a", "anna", restart=False), step("b")]
        v1 = engine.start_version(steps, None, 1)
        approve(v1, "a", date="2026-11-01")
        v2 = engine.start_version(steps, v1, 2)
        assert v2["approvals"] == [
            {
                "step_id": "a",
                "author": "anna",
                "date": "2026-11-01",
                "source_version": 1,
                "carried": True,
                "carried_from_version": 1,
            }
        ]
        assert ids(engine.available_approvals(v2)) == ["b"]

    def test_an_unfinished_step_always_needs_approval(self):
        steps = [step("a", restart=False), step("b", restart=False)]
        v1 = engine.start_version(steps, None, 1)
        approve(v1, "a")
        v2 = engine.start_version(steps, v1, 2)
        assert [a["step_id"] for a in v2["approvals"]] == ["a"]
        assert ids(engine.available_approvals(v2)) == ["b"]

    def test_a_carried_decision_keeps_its_source_version_through_several_versions(self):
        steps = [step("a", restart=False), step("b")]
        v1 = engine.start_version(steps, None, 1)
        approve(v1, "a", date="d1")
        v2 = engine.start_version(steps, v1, 2)
        v3 = engine.start_version(steps, v2, 3)
        carried = v3["approvals"][0]
        assert carried["source_version"] == 1 and carried["carried_from_version"] == 2
        assert carried["date"] == "d1" and carried["carried"] is True

    def test_when_every_step_is_carried_the_new_version_is_approved_at_once(self):
        # the bulk switch turned restart off for all steps
        steps = [step("a", restart=False), step("b", restart=False)]
        v1 = engine.start_version(steps, None, 1)
        approve(v1, "a", "b")
        v2 = engine.start_version(steps, v1, 2)
        assert v2["approved"] is True

    def test_the_bulk_switch_on_restarts_everything(self):
        v1 = engine.start_version([step("a", restart=False), step("b", restart=False)], None, 1)
        approve(v1, "a", "b")
        v2 = engine.start_version([step("a"), step("b")], v1, 2)
        assert v2["approvals"] == []

    @pytest.mark.parametrize(
        "changed",
        [
            {"name": "Renamed"},
            {"approver": "someone-else"},
            {"mode": "always"},
        ],
    )
    def test_a_changed_name_approver_or_unlock_rule_is_not_carried(self, changed):
        v1 = engine.start_version([step("a", "anna", restart=False)], None, 1)
        approve(v1, "a")
        v2 = engine.start_version([{**step("a", "anna", restart=False), **changed}], v1, 2)
        assert v2["approvals"] == []

    def test_changed_conditions_are_not_carried(self):
        before = [step("a", mode="custom"), step("b", mode="custom"), step("c", mode="custom", restart=False)]
        v1 = engine.start_version(before, None, 1)
        approve(v1, "c")
        after = [
            step("a", mode="custom"),
            step("b", mode="custom"),
            step("c", mode="custom", depends_on=["a"], restart=False),
        ]
        v2 = engine.start_version(after, v1, 2)
        assert v2["approvals"] == []

    def test_a_sequential_step_whose_earlier_steps_changed_is_not_carried(self):
        v1 = engine.start_version([step("a"), step("b", restart=False)], None, 1)
        approve(v1, "a", "b")
        v2 = engine.start_version([step("x"), step("a"), step("b", restart=False)], v1, 2)
        assert v2["approvals"] == []

    def test_a_changed_due_date_is_still_carried(self):
        v1 = engine.start_version([step("a", restart=False, due="2026-12-01")], None, 1)
        approve(v1, "a")
        v2 = engine.start_version([step("a", restart=False, due="2027-01-15")], v1, 2)
        assert len(v2["approvals"]) == 1

    def test_a_new_step_needs_approval(self):
        v1 = engine.start_version([step("a", restart=False)], None, 1)
        approve(v1, "a")
        v2 = engine.start_version([step("a", restart=False), step("new", mode="always")], v1, 2)
        assert [a["step_id"] for a in v2["approvals"]] == ["a"]
        assert ids(engine.available_approvals(v2)) == ["new"]

    def test_start_version_validates_the_workflow(self):
        with pytest.raises(WorkflowError):
            engine.start_version([], None, 1)


class TestConfigureLatest:
    def _approved_project(self, steps):
        v1 = engine.start_version(steps, None, 1)
        v2 = engine.start_version(steps, v1, 2)
        approve(v2, *ids(engine.available_approvals(v2)))
        return project_with(steps, v1, v2), v1, v2

    def test_without_versions_nothing_resets(self):
        project = project_with([step("a")])
        assert engine.configure_latest(project, [step("a", name="Other")]) is False
        assert project["workflow"][0]["name"] == "Other"

    @pytest.mark.parametrize(
        "change",
        [
            lambda steps: list(reversed(steps)),  # order
            lambda steps: [{**steps[0], "name": "Renamed"}, *steps[1:]],  # name
            lambda steps: [{**steps[0], "approver": "other"}, *steps[1:]],  # approver
            lambda steps: [*steps, step("c", mode="always")],  # a step added
            lambda steps: steps[:1],  # a step removed
            lambda steps: [steps[0], {**steps[1], "mode": "custom", "depends_on": ["a"]}],  # unlock rule
        ],
        ids=["order", "name", "approver", "added", "removed", "unlock"],
    )
    def test_order_names_approvers_and_conditions_reset_the_latest_version(self, change):
        steps = [step("a", mode="always"), step("b", mode="always")]
        project, v1, v2 = self._approved_project(steps)
        assert v2["approved"] is True
        v1_before = engine.clone(v1)
        assert engine.configure_latest(project, change(engine.snapshot(steps))) is True
        assert v2["approvals"] == [] and v2["approved"] is False
        assert "approved_by" not in v2 and "approved_at" not in v2
        assert project["stage"] == engine.IN_APPROVAL
        assert v2["workflow"] == project["workflow"]
        # older versions keep their configuration and decisions
        assert v1 == v1_before

    def test_changed_conditions_reset(self):
        steps = [step("a", mode="custom"), step("b", mode="custom"), step("c", mode="custom", depends_on=["a"])]
        v1 = engine.start_version(steps, None, 1)
        approve(v1, "a", "b")
        project = project_with(steps, v1)
        changed = [*steps[:2], {**steps[2], "depends_on": ["a", "b"]}]
        assert engine.configure_latest(project, changed) is True
        assert v1["approvals"] == []

    def test_due_dates_and_restart_switches_keep_the_decisions(self):
        steps = [step("a", due="2026-12-01"), step("b")]
        v1 = engine.start_version(steps, None, 1)
        approve(v1, "a")
        project = project_with(steps, v1)
        kept = [{**steps[0], "due": "2027-02-01", "restart": False}, {**steps[1], "restart": False}]
        assert engine.configure_latest(project, kept) is False
        assert [a["step_id"] for a in v1["approvals"]] == ["a"]
        # the latest version takes the new due dates and switches
        assert v1["workflow"][0]["due"] == "2027-02-01" and v1["workflow"][0]["restart"] is False

    def test_a_reset_lifts_a_request_for_corrections_as_the_prototype_does(self):
        steps = [step("a")]
        v1 = engine.start_version(steps, None, 1)
        project = project_with(steps, v1)
        engine.request_corrections(project, v1)
        engine.configure_latest(project, [step("a", name="Renamed")])
        assert v1["review_blocked"] is False
        assert ids(engine.available_approvals(v1)) == ["a"]

    def test_an_invalid_workflow_changes_nothing(self):
        steps = [step("a")]
        v1 = engine.start_version(steps, None, 1)
        approve(v1, "a")
        project = project_with(steps, v1)
        with pytest.raises(WorkflowError):
            engine.configure_latest(project, [step("a", mode="custom", depends_on=["gone"])])
        assert v1["approved"] is True and project["workflow"][0]["mode"] == "sequential"


class TestStatuses:
    def test_status_follows_the_latest_version(self):
        steps = [step("a"), step("b")]
        project = project_with(steps)
        assert engine.status_of(project) == engine.PREPARATION
        v1 = engine.start_version(steps, None, 1)
        project["versions"].append(v1)
        assert engine.status_of(project) == engine.IN_APPROVAL
        approve(v1, "a", "b")
        assert engine.status_of(project) == engine.APPROVED

    def test_step_status(self):
        steps = [step("a"), step("b"), step("c", mode="always")]
        project = project_with(steps)
        assert engine.step_status(project, "a") == engine.STEP_LOCKED
        v1 = engine.start_version(steps, None, 1)
        project["versions"].append(v1)
        assert [engine.step_status(project, s) for s in "abc"] == ["available", "locked", "available"]
        approve(v1, "a")
        assert [engine.step_status(project, s) for s in "abc"] == ["approved", "available", "available"]
        engine.request_corrections(project, v1)
        assert [engine.step_status(project, s) for s in "abc"] == ["approved", "paused", "paused"]

    def test_a_carried_step_is_approved_on_the_new_version(self):
        steps = [step("a", restart=False), step("b")]
        v1 = engine.start_version(steps, None, 1)
        approve(v1, "a")
        project = project_with(steps, v1, engine.start_version(steps, v1, 2))
        assert engine.step_status(project, "a") == engine.STEP_APPROVED
        assert engine.step_status(project, "b") == engine.STEP_AVAILABLE
