# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""
What the work item serializers ask of the acceptance engine (roadmap step C1):

* a new work item of kind approval gets its acceptance, with one step (``after_work_item_created``);
* a work item of kind review is made only by the workflow of its acceptance (``review_creation_error``);
* the state of a work item of kind approval or review belongs to the engine, so a person cannot set it
  (``system_managed_state_error``).

The errors answer 400 with ``{"error", "error_code"}``, as the other refusals around system-managed types do.
"""

from plane.db.models import IssueTypeKind, SYSTEM_MANAGED_ISSUE_TYPE_KINDS
from plane.utils.project_issue_types import IssueTypeChangeRejected

REVIEW_CREATED_BY_WORKFLOW_CODE = "WORK_ITEM_REVIEW_CREATED_BY_WORKFLOW"
STATE_SYSTEM_MANAGED_CODE = "WORK_ITEM_STATE_SYSTEM_MANAGED"


def refuse_review_creation(issue_type) -> None:
    """A new work item cannot be given the review kind by hand: steps are added through the acceptance workflow."""
    if issue_type is not None and issue_type.kind == IssueTypeKind.REVIEW:
        raise IssueTypeChangeRejected(
            {
                "error": "A review work item is created by adding a step to the workflow of its acceptance",
                "error_code": REVIEW_CREATED_BY_WORKFLOW_CODE,
            }
        )


def refuse_system_managed_state(instance, new_state) -> None:
    """The state of an approval or review work item is set by the acceptance engine only."""
    if instance is None or new_state is None or instance.state_id == getattr(new_state, "id", new_state):
        return
    issue_type = getattr(instance, "type", None)
    if issue_type is not None and issue_type.kind in SYSTEM_MANAGED_ISSUE_TYPE_KINDS:
        raise IssueTypeChangeRejected(
            {
                "error": (
                    "The state of an approval or review work item follows its acceptance and cannot be set by hand"
                ),
                "error_code": STATE_SYSTEM_MANAGED_CODE,
            }
        )


def after_work_item_created(issue, actor) -> None:
    """Give a new work item of kind approval its acceptance."""
    if issue.type_id is None:
        return
    from crum import get_current_user

    from plane.utils.approval.service import ensure_approval

    if actor is None or getattr(actor, "is_anonymous", False):
        actor = get_current_user()
        if actor is not None and actor.is_anonymous:
            actor = None
    ensure_approval(issue, actor)
