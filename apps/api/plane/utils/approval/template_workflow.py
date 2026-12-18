# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""
The acceptance workflow of a work item template.

A template step names a *group* that approves, not a person: a step has one approver, a group has many people, so
the person is chosen when the acceptance is created. A template with a ``workflow`` makes an acceptance (its work
item gets the approval type); it has no ``type_id`` of its own.

* the template payload holds ``workflow``: ``[{"key", "name", "approver_group_id", "due_offset_days"?, "unlock_mode"?,
  "depends_on"?, "restart_on_new_version"?}]`` (``validate_template_workflow``);
* applying the template in a project resolves each step with the people who may approve it there: members of the
  group (and the groups below it) who are active members of the project (``resolve_template_workflow``). A step
  nobody may approve there refuses the template (``unresolved``);
* the create request then carries the chosen approvers as ``approval_workflow``; ``creation_workflow_payload``
  turns it into the request of ``service.replace_workflow`` (the due date counts ``due_offset_days`` from the day
  the acceptance is created) and ``validate_creation_workflow`` checks it before the work item is saved.
"""

from __future__ import annotations

import datetime
import uuid
from types import SimpleNamespace

from plane.db.models import ApprovalUnlockMode, ProjectMember, User, UserGroup
from plane.utils.approval import engine
from plane.utils.approval.service import (
    MAX_STEPS,
    ApprovalRequestError,
    _clean_steps,
    replace_workflow,
    ensure_approval,
)
from plane.utils.user_groups import member_user_ids

MAX_DUE_OFFSET_DAYS = 3650


def _uuid(value):
    try:
        return uuid.UUID(str(value))
    except (ValueError, TypeError, AttributeError):
        return None


def _offset(value, label):
    if value in (None, ""):
        return None
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= MAX_DUE_OFFSET_DAYS:
        raise ValueError(f"{label}: due_offset_days must be a whole number of days from 0 to {MAX_DUE_OFFSET_DAYS}")
    return value


def validate_template_workflow(*, workspace_id, data) -> list[dict]:
    """The ``workflow`` of a template payload, checked and normalized. Raises ValueError."""
    if not isinstance(data, list) or not data:
        raise ValueError("workflow must be a list with at least one step")
    if len(data) > MAX_STEPS:
        raise ValueError(f"A workflow has at most {MAX_STEPS} steps")
    cleaned, keys = [], set()
    for index, entry in enumerate(data):
        if not isinstance(entry, dict):
            raise ValueError("Each workflow step must be an object")
        label = f"Step {index + 1}"
        key = str(entry.get("key") or "").strip()
        if not key or key in keys:
            raise ValueError(f"{label}: every step needs its own key")
        keys.add(key)
        name = str(entry.get("name") or "").strip()
        if not name or len(name) > 255:
            raise ValueError(f"{label}: a name of 1 to 255 characters is required")
        group_id = _uuid(entry.get("approver_group_id"))
        if (
            not group_id
            or not UserGroup.objects.filter(id=group_id, workspace_id=workspace_id, is_active=True).exists()
        ):
            raise ValueError(f"{label}: choose the group that approves")
        mode = entry.get("unlock_mode") or ApprovalUnlockMode.SEQUENTIAL
        if mode not in ApprovalUnlockMode.values:
            raise ValueError(f"{label}: invalid unlock mode")
        depends_on = entry.get("depends_on") or []
        if not isinstance(depends_on, list):
            raise ValueError(f"{label}: depends_on must be a list")
        cleaned.append(
            {
                "key": key,
                "name": name,
                "approver_group_id": str(group_id),
                "due_offset_days": _offset(entry.get("due_offset_days"), label),
                "unlock_mode": mode,
                "depends_on": [str(item) for item in depends_on],
                "restart_on_new_version": entry.get("restart_on_new_version", True) is not False,
            }
        )
    engine_steps = [
        {
            "id": step["key"],
            "mode": step["unlock_mode"],
            "depends_on": step["depends_on"] if step["unlock_mode"] == ApprovalUnlockMode.CUSTOM else [],
        }
        for step in cleaned
    ]
    try:
        engine.validate_workflow(engine_steps)
    except engine.WorkflowError as error:
        raise ValueError(error.message)
    return cleaned


def resolve_template_workflow(*, workspace_id, project_id, steps) -> list[dict]:
    """
    The steps for a project, each with the people who may approve it there (``candidates``) and ``unresolved``: True
    when there is nobody, which refuses the template.
    """
    if not isinstance(steps, list):
        return []
    in_project = set(
        ProjectMember.objects.filter(project_id=project_id, is_active=True).values_list("member_id", flat=True)
    )
    group_names = dict(
        UserGroup.objects.filter(
            workspace_id=workspace_id,
            id__in=[s.get("approver_group_id") for s in steps if _uuid(s.get("approver_group_id"))],
        ).values_list("id", "name")
    )
    resolved = []
    for step in steps:
        group_id = _uuid(step.get("approver_group_id"))
        people = (member_user_ids(workspace_id, [group_id]) & in_project) if group_id else set()
        users = User.objects.filter(id__in=people, is_active=True, is_bot=False).order_by("display_name")
        candidates = [{"id": str(user.id), "display_name": user.display_name} for user in users]
        resolved.append(
            {
                **step,
                "approver_group_name": group_names.get(group_id, ""),
                "candidates": candidates,
                "unresolved": not candidates,
            }
        )
    return resolved


def creation_workflow_payload(entries, today: datetime.date) -> list[dict]:
    """The chosen workflow of a create request as the request of ``replace_workflow``."""
    if not isinstance(entries, list):
        raise ApprovalRequestError("invalid_workflow", "The workflow must be a list of steps.")
    payload = []
    for entry in entries:
        if not isinstance(entry, dict):
            raise ApprovalRequestError("invalid_workflow", "Each step must be an object.")
        offset = entry.get("due_offset_days")
        if offset in (None, ""):
            due = None
        elif isinstance(offset, int) and not isinstance(offset, bool) and 0 <= offset <= MAX_DUE_OFFSET_DAYS:
            due = (today + datetime.timedelta(days=offset)).isoformat()
        else:
            raise ApprovalRequestError("invalid_due_date", "A due offset is a whole number of days.")
        payload.append(
            {
                "key": entry.get("key"),
                "name": entry.get("name"),
                "approver_id": entry.get("approver_id"),
                "due_date": due,
                "unlock_mode": entry.get("unlock_mode") or ApprovalUnlockMode.SEQUENTIAL,
                "depends_on": entry.get("depends_on") or [],
                "restart_on_new_version": entry.get("restart_on_new_version", True),
            }
        )
    return payload


def validate_creation_workflow(*, workspace_id, project_id, entries, today: datetime.date) -> list[dict]:
    """
    Check the chosen workflow before the work item is saved: the steps and the engine's rules, each approver a
    member of the project, and (when the step names a group) of that group. Returns the ``replace_workflow`` payload.
    """
    payload = creation_workflow_payload(entries, today)
    for step, entry in zip(payload, entries):
        group_id = _uuid(entry.get("approver_group_id"))
        if group_id is None:
            continue
        approver = _uuid(step["approver_id"])
        if approver is None or approver not in member_user_ids(workspace_id, [group_id]):
            raise ApprovalRequestError("invalid_approver", "The approver is not a member of the group of the step.")
    cleaned = _clean_steps(SimpleNamespace(project_id=project_id), payload, {})
    from plane.utils.approval.service import _engine_steps

    try:
        engine.validate_workflow(_engine_steps(cleaned))
    except engine.WorkflowError as error:
        raise ApprovalRequestError(error.code, error.message)
    return payload


def apply_creation_workflow(issue, payload, actor):
    """Give the new acceptance of ``issue`` the workflow instead of its default step."""
    approval = ensure_approval(issue, actor)
    if approval is not None:
        replace_workflow(approval, payload, actor)
