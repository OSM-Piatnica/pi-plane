# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""
Delegation of an approval step (roadmap step C8a). See ``docs/acceptance.md``.

The approver of a step, an owner of the acceptance or a project admin hands the step to someone else. What is chosen
(the roadmap leaves the details open):

* the new approver must be a person who may be an approver at all (an active member of the project, a guest
  included, as in ``service._check_approver``);
* the approver of the step and an owner may hand it only to a person in the same department as the approver (a
  department is the active department group a person belongs to, ``docs/departments.md``); when the approver has no
  department they cannot delegate to anyone;
* a project admin may hand the step to any member of the project, which is also the way out for an approver without a
  department;
* a step that already has a decision on the latest version cannot be delegated: the decision stays with the person
  who gave it. Any other step (locked, available or paused by a request for corrections) can;
* the step's ``approver_id`` is the approver of the workflow, so the change stays for the later versions too; the
  latest version's own copy of the workflow takes the new approver without resetting its approvals (nothing
  decided depends on the approver of an undecided step), older versions keep what they were approved under.

``check_delegation`` is the part without a database; the functions below it read and write the acceptance under the
same row lock as the other actions of ``plane.utils.approval.service``.
"""

from __future__ import annotations

from django.contrib.auth import get_user_model

from plane.db.models import ApprovalDecision, ApprovalEventVerb, ApprovalStep, ProjectMember
from plane.utils.approval.notifications import DELEGATED as EVENT_DELEGATED, queue_approval_notifications
from plane.utils.approval.service import (
    ApprovalRequestError,
    _check_approver,
    _lock,
    _set_approver,
    is_owner,
    is_project_admin,
    latest_version,
    record,
)
from plane.utils.departments import department_map


def check_delegation(*, is_admin, is_approver_or_owner, approver_department, candidate_department):
    """
    ``None`` when the step may be handed over, else the error code: ``delegate_not_allowed`` (not the approver, an
    owner or a project admin), ``no_department`` (the approver has none) or ``other_department``.
    """
    if is_admin:
        return None
    if not is_approver_or_owner:
        return "delegate_not_allowed"
    if approver_department is None:
        return "no_department"
    if candidate_department != approver_department:
        return "other_department"
    return None


REFUSALS = {
    "delegate_not_allowed": (
        "Only the approver of this step, an owner of the acceptance or a project admin can delegate it."
    ),
    "no_department": ("The approver belongs to no department, so the step can only be delegated by a project admin."),
    "other_department": "A step can only be delegated to someone in the same department as its approver.",
}


def _roles(approval, step, user):
    return {
        "is_admin": is_project_admin(approval.project_id, user),
        "is_approver_or_owner": step.approver_id == user.id or is_owner(approval, user),
    }


def _decided(approval, step) -> bool:
    latest = latest_version(approval)
    return latest is not None and ApprovalDecision.objects.filter(version=latest, step=step).exists()


def delegable_step_ids(approval, steps, user) -> list[str]:
    """The steps the person may start delegating: without a decision on the latest version, and theirs to hand over."""
    latest = latest_version(approval)
    decided = (
        {str(step_id) for step_id in ApprovalDecision.objects.filter(version=latest).values_list("step_id", flat=True)}
        if latest
        else set()
    )
    admin = is_project_admin(approval.project_id, user)
    owner = None
    found = []
    for step in steps:
        if str(step.id) in decided:
            continue
        if admin or step.approver_id == user.id:
            found.append(str(step.id))
            continue
        if owner is None:
            owner = is_owner(approval, user)
        if owner:
            found.append(str(step.id))
    return found


def delegation_candidates(approval, step, user) -> list[dict]:
    """
    ``[{"id", "department_id"}]``: who the person may hand the step to (see the module text), never the current
    approver. Empty for a person who may not delegate this step at all.
    """
    roles = _roles(approval, step, user)
    if not (roles["is_admin"] or roles["is_approver_or_owner"]) or _decided(approval, step):
        return []
    members = ProjectMember.objects.filter(
        project_id=approval.project_id,
        is_active=True,
        member__is_active=True,
        member__is_bot=False,
    ).exclude(member_id=step.approver_id)
    member_ids = set(members.values_list("member_id", flat=True))
    involved = member_ids | ({step.approver_id} if step.approver_id else set())
    departments = department_map(approval.workspace_id, involved)
    approver_department = departments.get(step.approver_id)
    if roles["is_admin"]:
        wanted = member_ids
    elif approver_department is None:
        wanted = set()
    else:
        wanted = {user_id for user_id in member_ids if departments.get(user_id) == approver_department}
    names = dict(get_user_model().objects.filter(pk__in=wanted).values_list("id", "display_name"))
    ordered = sorted(wanted, key=lambda user_id: ((names.get(user_id) or "").casefold(), str(user_id)))
    return [
        {"id": str(user_id), "department_id": str(departments[user_id]) if user_id in departments else None}
        for user_id in ordered
    ]


def delegate_step(approval, step, new_approver_id, actor) -> ApprovalStep:
    """
    Hand a step to another approver (see the module text). Takes the row lock of the acceptance, checks again against
    what is saved, changes the step and its sub-item, the latest version's copy of the workflow, writes the history
    and tells the new approver once the transaction has committed.
    """
    approval = _lock(approval)
    step = ApprovalStep.objects.select_related("issue").get(pk=step.pk)
    roles = _roles(approval, step, actor)
    if not (roles["is_admin"] or roles["is_approver_or_owner"]):
        raise ApprovalRequestError("delegate_not_allowed", REFUSALS["delegate_not_allowed"], 403)
    if _decided(approval, step):
        raise ApprovalRequestError(
            "step_decided", "This step is already decided on the latest version, so it can no longer be delegated.", 409
        )
    new_id = _check_approver(approval.project_id, new_approver_id)
    if new_id == step.approver_id:
        raise ApprovalRequestError("same_approver", "This person already approves the step.")
    departments = department_map(approval.workspace_id, [new_id, step.approver_id] if step.approver_id else [new_id])
    refusal = check_delegation(
        is_admin=roles["is_admin"],
        is_approver_or_owner=roles["is_approver_or_owner"],
        approver_department=departments.get(step.approver_id),
        candidate_department=departments.get(new_id),
    )
    if refusal:
        raise ApprovalRequestError(refusal, REFUSALS[refusal], 403)

    old_id = step.approver_id
    _set_approver(step.issue, old_id, new_id)
    step.approver_id = new_id
    step.save(update_fields=["approver", "updated_at"])

    latest = latest_version(approval)
    if latest is not None:
        snapshot = [dict(entry) for entry in (latest.workflow_snapshot or [])]
        for entry in snapshot:
            if entry.get("id") == str(step.id):
                entry["approver"] = str(new_id)
        latest.workflow_snapshot = snapshot
        latest.save(update_fields=["workflow_snapshot", "updated_at"])

    record(
        approval,
        ApprovalEventVerb.DELEGATED,
        actor,
        version=latest,
        payload={
            "step_id": str(step.id),
            "step_name": step.name,
            "from": str(old_id) if old_id else None,
            "to": str(new_id),
        },
        comment=f"delegated {step.name}",
    )
    queue_approval_notifications(approval, actor, latest, [{"event": EVENT_DELEGATED, "step_ids": [str(step.id)]}])
    return step
