# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""
Removing the file of a version (roadmap step C8d). Withdrawing (``withdrawal.py``) keeps the file in the store; this
is for a file that must not be kept at all: another client's, or something that must not be seen.

Who may:

* **Nobody has decided on the version** (no approval of its own, no request for corrections; remarks do not count):
  whoever added the version, a project admin and an admin of the workspace.
* **Somebody has decided on it**: a project admin and an admin of the workspace only, and they must give a reason.

The file goes for good (``plane.utils.document_store.service.purge_version``: bytes, remarks, replies; a document left
with no kept version goes with its attachment row). The version stays in the history as a marker for everyone: its
number, who removed the file, when and why, and its decisions, but no name, thumbnail or file. A version that was
still the latest is withdrawn at the same time, so the acceptance goes back to the version before it (to
``preparation`` when it was the only one); the approvers who were asked are told as they are for a withdrawal.
"""

from __future__ import annotations

from django.utils import timezone

from plane.db.models import ApprovalEventVerb, ApprovalVersion, WorkspaceMember
from plane.utils.approval.notifications import VERSION_WITHDRAWN, queue_approval_notifications
from plane.utils.approval.service import (
    ApprovalRequestError,
    _lock,
    is_project_admin,
    latest_version,
    record,
    sync_states,
)
from plane.utils.approval.withdrawal import decided_on, mark_withdrawn, steps_needing_approval
from plane.utils.document_store.base import DocumentStoreError
from plane.utils.document_store.service import purge_version

WORKSPACE_ADMIN_ROLE = 20
MAX_REASON_LENGTH = 1000


def is_workspace_admin(approval, user) -> bool:
    return WorkspaceMember.objects.filter(
        workspace_id=approval.workspace_id, member=user, role=WORKSPACE_ADMIN_ROLE, is_active=True
    ).exists()


def removal_rule(approval, user, version, decided: bool | None = None) -> str | None:
    """
    ``"free"`` when the person may remove the file of `version` without a reason (nobody has decided on it),
    ``"admin"`` when they may, but must give one (somebody has), None when they may not.
    """
    if version.file_removed_at is not None:
        return None
    decided = decided_on(version) if decided is None else decided
    admin = is_project_admin(approval.project_id, user) or is_workspace_admin(approval, user)
    if decided:
        return "admin" if admin else None
    added_it = user.id in (version.created_by_id, getattr(version.document_version, "uploaded_by_id", None))
    return "free" if admin or added_it else None


def remove_version_file(approval, actor, number, reason=""):
    """
    Remove the file of version `number`. Returns ``(version, remote_file_remains)``. Run inside
    ``transaction.atomic()``.
    """
    approval = _lock(approval)
    version = (
        ApprovalVersion.objects.filter(approval=approval, number=number)
        .select_related("document_version__document")
        .first()
    )
    if version is None:
        raise ApprovalRequestError("not_found", "Version not found.", 404)
    if version.file_removed_at is not None:
        raise ApprovalRequestError("file_removed", "The file of this version was already removed.", 409)
    decided = decided_on(version)
    rule = removal_rule(approval, actor, version, decided)
    if rule is None:
        raise ApprovalRequestError(
            "not_allowed",
            "Somebody has decided on this version, so only a project admin or a workspace admin can remove its file."
            if decided
            else "Only whoever added the version, a project admin or a workspace admin can remove its file.",
            403,
        )
    reason = str(reason or "").strip()
    if len(reason) > MAX_REASON_LENGTH:
        raise ApprovalRequestError("reason_too_long", "The reason is too long.")
    if rule == "admin" and not reason:
        raise ApprovalRequestError("reason_required", "Give the reason for removing the file of a decided version.")

    latest = latest_version(approval)
    was_latest = latest is not None and latest.pk == version.pk
    needing = []
    if was_latest:
        needing = steps_needing_approval(
            version.workflow_snapshot, version.decisions.filter(carried=True).values_list("step_id", flat=True)
        )

    remote_remains = False
    document_version = version.document_version
    document_retired = False
    if document_version is not None:
        try:
            result = purge_version(document_version.document, document_version)
        except DocumentStoreError as error:
            raise ApprovalRequestError(error.code, error.message, error.http_status) from None
        remote_remains, document_retired = result.remote_file_remains, result.document_retired

    restored = None
    if was_latest:
        restored = mark_withdrawn(approval, version, actor)
    if document_retired and approval.document_id == document_version.document_id:
        approval.document = None
        approval.save(update_fields=["document", "updated_at"])

    version.file_removed_at = timezone.now()
    version.file_removed_by = actor
    version.file_removal_reason = reason
    version.save(update_fields=["file_removed_at", "file_removed_by", "file_removal_reason", "updated_at"])

    record(
        approval,
        ApprovalEventVerb.FILE_REMOVED,
        actor,
        version=version,
        payload={
            "number": version.number,
            "had_decisions": decided,
            "reason": reason,
            "restored_version": restored.number if restored else None,
            "remote_file_remains": remote_remains,
        },
        comment=f"removed the file of version {version.number}",
    )
    if was_latest:
        sync_states(approval, actor)
        queue_approval_notifications(approval, actor, version, [{"event": VERSION_WITHDRAWN, "step_ids": needing}])
    return version, remote_remains
