# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""
The acceptance engine: a port of ``dist/workflow.js`` of the Studio opakowań v5 prototype (roadmap step C1).

Pure functions over plain dictionaries, with no database, so the rules can be read and tested next to the
prototype. Each function keeps the boundary and the name of its JavaScript original (in snake case): ``prerequisites``,
``validateWorkflow``, ``availableApprovals``, ``nextApproval``, ``isComplete``, ``startVersion``, ``configureLatest``
and ``approveNext``, plus ``defaultWorkflow`` and ``snapshot``. ``request_corrections`` and ``status_of`` /
``step_status`` are not in ``workflow.js``: the first is the rule of the prototype's ``app.js``, the others map its
stages onto Pi-Plane's statuses. ``plane.utils.approval.service`` reads the database into these shapes, runs the
engine and writes the result back.

Shapes (the prototype's, with snake-case keys):

* a **step**: ``{"id", "name", "approver", "due", "restart", "mode", "depends_on"}``; ``mode`` is ``"sequential"``
  (after all earlier steps, the default), ``"custom"`` (after the steps in ``depends_on``; none means from the start)
  or ``"always"`` (from the start, still required);
* an **approval** (a decision on a step): ``{"step_id", "author", "date", "source_version", "carried",
  "carried_from_version"}``; ``source_version`` is the number of the version the decision was given on, which a
  carried decision keeps;
* a **version**: ``{"number", "workflow": [steps], "approvals": [approvals], "review_blocked", "approved",
  "approved_at", "approved_by"}``; each version keeps its own copy of the workflow and its own decisions;
* a **project** (an acceptance): ``{"workflow": [steps], "versions": [versions, oldest first]}``.

The prototype's error messages are Polish; here each error carries a code (``WorkflowError.code``) and an English
message.
"""

from __future__ import annotations

import copy

SEQUENTIAL = "sequential"
CUSTOM = "custom"
ALWAYS = "always"
UNLOCK_MODES = (SEQUENTIAL, CUSTOM, ALWAYS)

# Statuses of an acceptance (the prototype's stages "Brief", "Do akceptacji", "Poprawki", "Zatwierdzone")
PREPARATION = "preparation"
IN_APPROVAL = "in_approval"
CORRECTIONS_REQUESTED = "corrections_requested"
APPROVED = "approved"

# Statuses of a step on the latest version
STEP_LOCKED = "locked"
STEP_AVAILABLE = "available"
STEP_APPROVED = "approved"
STEP_PAUSED = "paused"

DEFAULT_STEP_NAME = "Akceptacja projektu"


class WorkflowError(ValueError):
    """A rule of the engine refuses a configuration or a decision."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def _mode(step) -> str:
    return step.get("mode") or SEQUENTIAL


def default_workflow(owner, due, make_id, name: str = DEFAULT_STEP_NAME) -> list[dict]:
    """``defaultWorkflow``: one sequential step, approved by the owner, restarted by a new version."""
    return [
        {
            "id": make_id(),
            "name": name,
            "approver": owner,
            "due": due,
            "restart": True,
            "mode": SEQUENTIAL,
            "depends_on": [],
        }
    ]


def snapshot(steps) -> list[dict]:
    """``snapshot``: a copy of the steps, with the unlock mode and its conditions filled in."""
    return [{**step, "mode": _mode(step), "depends_on": list(step.get("depends_on") or [])} for step in steps]


def prerequisites(steps, step) -> list:
    """``prerequisites``: the IDs of the steps that must be approved before ``step`` can be."""
    mode = _mode(step)
    if mode == ALWAYS:
        return []
    if mode == CUSTOM:
        return list(step.get("depends_on") or [])
    index = next(i for i, other in enumerate(steps) if other["id"] == step["id"])
    return [other["id"] for other in steps[:index]]


def validate_workflow(steps) -> bool:
    """
    ``validateWorkflow``: refuse a workflow without steps, with two steps of one ID, with an unknown unlock mode,
    with a condition on a step that is not there (or on itself), or whose conditions form a cycle.
    """
    if not steps:
        raise WorkflowError("empty_workflow", "A workflow needs at least one step.")
    ids = {step["id"] for step in steps}
    if len(ids) != len(steps):
        raise WorkflowError("duplicate_step", "Steps must have different IDs.")
    graph = {step["id"]: prerequisites(steps, step) for step in steps}
    for step in steps:
        if _mode(step) not in UNLOCK_MODES:
            raise WorkflowError("invalid_unlock_mode", "Invalid unlock mode.")
        for step_id in graph[step["id"]]:
            if step_id not in ids:
                raise WorkflowError("missing_dependency", "An unlock condition points at a step that was removed.")
            if step_id == step["id"]:
                raise WorkflowError("self_dependency", "A step cannot depend on its own approval.")
    visiting, done = set(), set()

    def visit(step_id):
        if step_id in visiting:
            raise WorkflowError(
                "cycle", "The unlock conditions form a cycle. Change the dependencies or the order of the steps."
            )
        if step_id in done:
            return
        visiting.add(step_id)
        for prerequisite in graph[step_id]:
            visit(prerequisite)
        visiting.discard(step_id)
        done.add(step_id)

    for step in steps:
        visit(step["id"])
    return True


def available_approvals(version) -> list[dict]:
    """``availableApprovals``: the steps of a version that can be approved now, in workflow order."""
    if version.get("review_blocked"):
        return []
    done = {approval["step_id"] for approval in version["approvals"]}
    workflow = version["workflow"]
    return [
        step
        for step in workflow
        if step["id"] not in done and all(step_id in done for step_id in prerequisites(workflow, step))
    ]


def next_approval(version):
    """``nextApproval``: the first available step, or None."""
    available = available_approvals(version)
    return available[0] if available else None


def is_complete(version) -> bool:
    """``isComplete``: every step of the version is approved (all steps are required)."""
    approved = {approval["step_id"] for approval in version["approvals"]}
    return len(version["workflow"]) > 0 and all(step["id"] in approved for step in version["workflow"])


def _same_unlock(a, b, old_steps, new_steps) -> bool:
    """``sameUnlock``: the same unlock mode, and the same prerequisites in either workflow."""
    return _mode(a) == _mode(b) and sorted(map(str, prerequisites(old_steps, a))) == sorted(
        map(str, prerequisites(new_steps, b))
    )


def start_version(steps, previous, number) -> dict:
    """
    ``startVersion``: the workflow and decisions of a new version, given the current steps and the previous version
    (None for the first).

    A step with restart off keeps its approval from the previous version when its name, approver and unlock
    conditions are unchanged; the carried approval keeps its author, date and source version, and records the
    version it was carried from. Every other step needs approval again. A version whose steps are all carried is
    approved at once.
    """
    validate_workflow(steps)
    workflow = snapshot(steps)
    approvals = []
    previous_workflow = (previous or {}).get("workflow") or []
    previous_approvals = (previous or {}).get("approvals") or []
    for step in workflow:
        old = next((s for s in previous_workflow if s["id"] == step["id"]), None)
        approval = next((a for a in previous_approvals if a["step_id"] == step["id"]), None)
        if (
            not step.get("restart")
            and approval
            and old is not None
            and old.get("approver") == step.get("approver")
            and old.get("name") == step.get("name")
            and _same_unlock(old, step, previous_workflow, workflow)
        ):
            source = approval.get("source_version")
            approvals.append(
                {
                    **approval,
                    "carried": True,
                    "source_version": source if source is not None else previous["number"],
                    "carried_from_version": previous["number"],
                }
            )
    version = {"number": number, "workflow": workflow, "approvals": approvals, "review_blocked": False}
    version["approved"] = is_complete(version)
    return version


def _workflow_changed(old_steps, new_steps) -> bool:
    """The test of ``configureLatest``: order, IDs, names, approvers or unlock conditions differ."""
    if len(old_steps) != len(new_steps):
        return True
    for old, new in zip(old_steps, new_steps):
        if (
            old["id"] != new["id"]
            or old.get("name") != new.get("name")
            or old.get("approver") != new.get("approver")
            or not _same_unlock(old, new, old_steps, new_steps)
        ):
            return True
    return False


def configure_latest(project, steps) -> bool:
    """
    ``configureLatest``: set the workflow of an acceptance, and apply it to its latest version.

    Changing the order, the names, the approvers or the unlock conditions (adding or removing a step included)
    resets every approval of the latest version, and also lifts a request for corrections on it, as the prototype
    does. Changing due dates or restart switches keeps the decisions. Older versions are never touched. Returns
    whether the approvals were reset.
    """
    validate_workflow(steps)
    workflow = snapshot(steps)
    project["workflow"] = workflow
    versions = project.get("versions") or []
    if not versions:
        return False
    latest = versions[-1]
    changed = _workflow_changed(latest["workflow"], workflow)
    latest["workflow"] = snapshot(workflow)
    if changed:
        latest["approvals"] = []
        latest["approved"] = False
        latest["review_blocked"] = False
        latest.pop("approved_by", None)
        latest.pop("approved_at", None)
        project["stage"] = IN_APPROVAL
    return changed


def approve_next(version, step_id, date) -> dict:
    """
    ``approveNext``: record the approval of one step on a version, checking again that the step is available.

    The decision is given in the name of the step's approver. When it is the last step, the version is approved by
    that approver at that date. Returns the step.
    """
    if version.get("review_blocked"):
        raise WorkflowError("review_blocked", "Add a corrected version first.")
    step = next((s for s in available_approvals(version) if s["id"] == step_id), None)
    if step is None:
        raise WorkflowError("step_not_available", "Finish the earlier required approval steps first.")
    version["approvals"].append(
        {
            "step_id": step_id,
            "author": step.get("approver"),
            "date": date,
            "source_version": version["number"],
            "carried": False,
            "carried_from_version": None,
        }
    )
    version["approved"] = is_complete(version)
    if version["approved"]:
        version["approved_at"] = date
        version["approved_by"] = step.get("approver")
    return step


def request_corrections(project, version) -> None:
    """
    The prototype's "Zgłoś poprawki" (``app.js``): only on the latest version; pauses its approvals until a new
    version is added.
    """
    versions = project.get("versions") or []
    if not versions or versions[-1] is not version:
        raise WorkflowError("not_latest_version", "Request corrections on the latest version.")
    if version.get("review_blocked"):
        raise WorkflowError("review_blocked", "Corrections were already requested; add a corrected version first.")
    version["review_blocked"] = True
    project["stage"] = CORRECTIONS_REQUESTED


def status_of(project) -> str:
    """The status of an acceptance, from its latest version."""
    versions = project.get("versions") or []
    if not versions:
        return PREPARATION
    latest = versions[-1]
    if latest.get("review_blocked"):
        return CORRECTIONS_REQUESTED
    if latest.get("approved"):
        return APPROVED
    return IN_APPROVAL


def step_status(project, step_id) -> str:
    """
    The status of a step on the latest version: approved (carried decisions included), available, paused (by a
    request for corrections) or locked (no version yet, or conditions not met).
    """
    versions = project.get("versions") or []
    if not versions:
        return STEP_LOCKED
    latest = versions[-1]
    if any(approval["step_id"] == step_id for approval in latest["approvals"]):
        return STEP_APPROVED
    if latest.get("review_blocked"):
        return STEP_PAUSED
    if any(step["id"] == step_id for step in available_approvals(latest)):
        return STEP_AVAILABLE
    return STEP_LOCKED


def clone(value):
    """A deep copy, for callers that keep the state they passed in."""
    return copy.deepcopy(value)
