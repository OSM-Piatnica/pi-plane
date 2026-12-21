# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""
Withdrawal of a version sent by mistake (roadmap step C8b, SPEC-05: "wycofanie rundy przez ownera ... zostaje w
historii"). See ``docs/acceptance.md``.

The owner (or a project admin) withdraws the latest version while nobody has decided on it: no approval was given
on it (a decision carried from an earlier version is not a decision of this version) and no request for corrections
was made on it. The version is kept, marked withdrawn, with its number; the acceptance goes back to the state before
it. In engine terms the engine's ``project["versions"]`` simply ends one version earlier: the previous version is the
latest again (``preparation`` when the withdrawn one was the first), its decisions and its own copy of the workflow
are as they were, and the steps that the withdrawn version made available lock again, because the service computes
every state from the latest version that is not withdrawn. The document stays in the store.
"""

from __future__ import annotations

from django.utils import timezone

from plane.db.models import ApprovalEventVerb
from plane.utils.approval.notifications import VERSION_WITHDRAWN, queue_approval_notifications
from plane.utils.approval.service import (
    ApprovalRequestError,
    _lock,
    can_configure,
    latest_version,
    record,
    sync_states,
)


def steps_needing_approval(workflow, carried_step_ids) -> list[str]:
    """The IDs of the steps of a version's workflow that were asked for approval: those without a carried decision."""
    carried = {str(step_id) for step_id in carried_step_ids}
    return [step["id"] for step in (workflow or []) if step["id"] not in carried]


def decided_on(version) -> bool:
    """Whether somebody has decided on a version: an approval given on it, or a request for corrections."""
    return version.decisions.filter(carried=False).exists() or version.correction_requests.exists()


def can_withdraw(approval, user, latest=None) -> bool:
    """Whether the person may withdraw the latest version now."""
    latest = latest_version(approval) if latest is None else latest
    return latest is not None and can_configure(approval, user) and not decided_on(latest)


def mark_withdrawn(approval, version, actor):
    """
    Mark the latest version withdrawn and point the acceptance at the version before it (None when there is none).
    Returns that version. The caller records the event and calls ``sync_states``.
    """
    version.withdrawn_at = timezone.now()
    version.withdrawn_by = actor
    version.save(update_fields=["withdrawn_at", "withdrawn_by", "updated_at"])
    restored = latest_version(approval)
    approval.current_version = restored
    approval.save(update_fields=["current_version", "updated_at"])
    return restored


def withdraw_version(approval, actor, number=None):
    """
    Withdraw the latest version. ``number``, when given, must be that version. Returns the withdrawn version. Run
    inside ``transaction.atomic()``.
    """
    approval = _lock(approval)
    if not can_configure(approval, actor):
        raise ApprovalRequestError(
            "not_allowed", "Only an owner of the acceptance or a project admin can do this.", 403
        )
    version = latest_version(approval)
    if version is None:
        raise ApprovalRequestError("no_version", "There is no version to withdraw.")
    if number is not None and int(number) != version.number:
        raise ApprovalRequestError("not_latest_version", "Only the latest version can be withdrawn.", 409)
    if decided_on(version):
        raise ApprovalRequestError(
            "version_decided", "Somebody has already decided on this version; it cannot be withdrawn.", 409
        )
    # who was asked for approval: the steps that did not keep a carried decision
    needing = steps_needing_approval(
        version.workflow_snapshot, version.decisions.filter(carried=True).values_list("step_id", flat=True)
    )

    restored = mark_withdrawn(approval, version, actor)
    record(
        approval,
        ApprovalEventVerb.VERSION_WITHDRAWN,
        actor,
        version=version,
        payload={"number": version.number, "restored_version": restored.number if restored else None},
        comment=f"withdrew version {version.number}",
    )
    sync_states(approval, actor)
    queue_approval_notifications(approval, actor, version, [{"event": VERSION_WITHDRAWN, "step_ids": needing}])
    return version
