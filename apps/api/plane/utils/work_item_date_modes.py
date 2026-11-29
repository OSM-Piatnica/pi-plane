# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Date modes of a work item (SPEC-03): which of its dates are firm and which are estimates.

The modes add no date: they say how to read the existing ones (``start_date``, ``finish_date``, ``target_date``; see
"Work item dates" in ``docs/plans/workflow-roadmap.md``).

* ``both`` (the default): start and finish are firm. Every timeline relation is a hard rule, as before the modes.
* ``start_known``: the start is firm, the finish (and so the duration) is an estimate. A timeline rule that compares
  the finish of such a work item is not refused when it is broken: the change is saved and the answer carries a
  warning (``relation_warnings``), and the "move dependents" offer does not push anything through that finish.
* ``deadline_known``: the due date is the firm date, start and finish are estimates of when the work can happen. The
  relations behave as for ``both`` (predecessors push the work item through the offer, which warns when its finish
  passes the due date, ``deadline_overrun_days``); the schedule analysis gives the latest start that still meets the
  due date (``latest_start_for_due``).

Why the mode is stored and not derived from the dates: a work item in ``start_known`` or ``deadline_known`` has the
same dates filled as one in ``both``. The estimate is still a start and a finish, which the timeline, the duration and
the schedule analysis need; only the person knows which of them is firm. A mode derived from missing dates (no finish
means ``start_known``, no start means ``deadline_known``) would leave the work item without a length, so without a bar,
a duration or a latest start.

This module holds no model import, so the ``Issue`` model can take its choices from here.
"""

DATE_MODE_BOTH = "both"
DATE_MODE_START_KNOWN = "start_known"
DATE_MODE_DEADLINE_KNOWN = "deadline_known"

DATE_MODE_CHOICES = (
    (DATE_MODE_BOTH, "Start and finish known"),
    (DATE_MODE_START_KNOWN, "Start known, finish estimated"),
    (DATE_MODE_DEADLINE_KNOWN, "Due date known, start estimated"),
)
DATE_MODES = frozenset(value for value, _ in DATE_MODE_CHOICES)

RELATION_DATE_ESTIMATE_WARNING = "relation_date_estimate"

# The dates a timeline rule compares, from the point of view of the work item it is read from: (its date, the related
# work item's date). The same pairs as ``issue_relation_constraints.is_timeline_relation_satisfied``.
_COMPARED_FIELDS = {
    "blocked_by": ("start_date", "finish_date"),
    "blocking": ("finish_date", "start_date"),
    "start_before": ("start_date", "start_date"),
    "start_after": ("start_date", "start_date"),
    "finish_before": ("finish_date", "finish_date"),
    "finish_after": ("finish_date", "finish_date"),
    "start_before_finish": ("start_date", "finish_date"),
    "finish_after_start": ("finish_date", "start_date"),
}


def date_mode_of(issue, override=None) -> str:
    """The date mode of a work item (or ``override`` when a request changes it); ``both`` when it has none."""
    mode = override if override is not None else getattr(issue, "date_mode", None)
    return mode if mode in DATE_MODES else DATE_MODE_BOTH


def estimated_fields(date_mode) -> frozenset:
    """The dates a timeline rule may not be refused for, because they are only an estimate in this mode."""
    if date_mode == DATE_MODE_START_KNOWN:
        return frozenset({"finish_date"})
    return frozenset()


def compared_fields(relation_type):
    """(the date of the work item the rule is read from, the date of the related one) that the rule compares."""
    return _COMPARED_FIELDS[relation_type]


def compares_estimate(relation_type, issue_mode, related_mode) -> bool:
    """Whether a timeline rule compares a date that is only an estimate on either side, so it only warns."""
    fields = _COMPARED_FIELDS.get(relation_type)
    if fields is None:
        return False
    issue_field, related_field = fields
    return issue_field in estimated_fields(issue_mode) or related_field in estimated_fields(related_mode)


def relation_estimate_warning(relation_type, issue_ref: str, related_ref: str, lag: int = 0) -> dict:
    """
    A broken rule that was let through because it compares an estimated finish. The keys are those of the conflict
    error (``issue_relation_constraints.date_violation_error``), so the web app can say which rule and which work
    items, under a code of its own.
    """
    return {
        "warning": (
            f"The dates of {issue_ref} and {related_ref} do not meet their {relation_type} relation; "
            "it is not enforced because the finish is an estimate."
        ),
        "warning_code": RELATION_DATE_ESTIMATE_WARNING,
        "relation_type": relation_type,
        "issue_ref": issue_ref,
        "related_ref": related_ref,
        "lag_days": lag,
    }
