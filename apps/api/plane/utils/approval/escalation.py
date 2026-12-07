# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""
Escalation of an approval step after its due date (roadmap step C8c, an extension from SPEC-05). See
``docs/acceptance.md``.

A periodic task (``plane.bgtasks.approval_escalation_task``) looks for the steps of an acceptance that can be approved
now and are late, and escalates each of them once:

* **Which steps.** The acceptance is in approval (not paused by a request for corrections, not approved), the step is
  available on the latest version (conditions met, not decided: a locked step is not late, it cannot be approved yet)
  and has a due date (the due date of its sub-item).
* **When it is late.** From ``ESCALATION_HOUR`` o'clock of the calendar day after the due date, in the timezone of the
  project. Working days are not looked at: a due date is a date, and the day after is simply the next one.
* **Once.** The history event ``escalated`` records the step, the due date and the version number. A step with an
  event for the same three is not escalated again, so a second run does nothing; a changed due date or a new version
  that makes the step wait again is a new combination, and escalates again when it is late.
* **Who hears.** The owners (assignees of the work item, directly or through a group), the approver of the step and
  the heads of the approver's department. The heads are the group admins of the department group (``GroupRole.ADMIN``
  of ``UserGroupMember``): a department has no other lead. An approver outside every department has no head to tell.
  Visibility and mail preferences are those of the other acceptance events (``plan_notifications``); nobody is the
  actor, because it is an event of the system.

The functions without a database come first.
"""

from __future__ import annotations

import datetime
from collections import defaultdict

import pytz

ESCALATION_HOUR = 9


def escalation_start(due, timezone_name):
    """The first moment a step due on ``due`` is late: the next day at ``ESCALATION_HOUR`` in the project's timezone."""
    try:
        zone = pytz.timezone(timezone_name or "UTC")
    except pytz.UnknownTimeZoneError:
        zone = pytz.UTC
    next_day = datetime.datetime.combine(due + datetime.timedelta(days=1), datetime.time(ESCALATION_HOUR))
    return zone.localize(next_day)


def is_late(due, now, timezone_name):
    """Whether a step due on the date ``due`` is late at the aware datetime ``now``."""
    return due is not None and now >= escalation_start(due, timezone_name)


def escalation_key(step_id, due, version_number):
    """What one escalation is recorded for, and what a second run looks for."""
    return (str(step_id), due.isoformat() if hasattr(due, "isoformat") else str(due), version_number)


def escalation_recipients(steps, owner_ids, heads_by_approver):
    """
    ``{user id: [step ids]}``: who is told about the escalated ``steps`` (``[{"id", "approver"}]``) and of which.

    Owners hear about all of them, an approver about their own steps, and the heads of an approver's department
    (``heads_by_approver``: ``{approver id: [head ids]}``) about the steps of that approver.
    """
    found = defaultdict(list)

    def add(user_id, step_id):
        if step_id not in found[str(user_id)]:
            found[str(user_id)].append(step_id)

    for step in steps:
        step_id = str(step["id"])
        for owner in owner_ids:
            add(owner, step_id)
        approver = step.get("approver")
        if approver:
            add(approver, step_id)
            for head in heads_by_approver.get(str(approver), ()):
                add(head, step_id)
    return dict(found)


# --- The database --------------------------------------------------------------------------------------------------


def department_head_ids(workspace_id, approver_ids):
    """``{approver id: [head ids]}``: the group admins of the active department each approver belongs to."""
    from plane.db.models import GroupRole, UserGroupMember
    from plane.utils.departments import department_map

    departments = {
        str(user): str(group)
        for user, group in department_map(workspace_id, [str(approver) for approver in approver_ids]).items()
    }
    if not departments:
        return {}
    heads = defaultdict(list)
    for group_id, user_id in UserGroupMember.objects.filter(
        workspace_id=workspace_id, group_id__in=set(departments.values()), role=GroupRole.ADMIN
    ).values_list("group_id", "user_id"):
        heads[str(group_id)].append(str(user_id))
    return {approver: sorted(heads[group]) for approver, group in departments.items() if heads.get(group)}


def candidate_approval_ids(now):
    """
    The acceptances that may have a late step: in approval, not in an archived or deleted project, with a step due
    before today (a step is never late before its due date has passed in every timezone).
    """
    from plane.db.models import Approval, ApprovalStatus

    return list(
        Approval.objects.filter(
            status=ApprovalStatus.IN_APPROVAL,
            issue__deleted_at__isnull=True,
            issue__archived_at__isnull=True,
            project__archived_at__isnull=True,
            steps__deleted_at__isnull=True,
            steps__issue__deleted_at__isnull=True,
            steps__issue__target_date__lte=now.date(),
        )
        .values_list("id", flat=True)
        .distinct()
    )


def escalate_approval(approval_id, now):
    """
    Escalate the late steps of one acceptance that were not escalated yet: write the history event of each, under the
    lock the acceptance service takes, so a decision made at the same moment is either seen or comes after.

    Returns ``[{"id", "name", "approver", "due", "version"}]`` for the steps escalated now, in workflow order (empty
    when there is nothing to do), for the caller to tell the people concerned.
    """
    from django.db import transaction

    from plane.db.models import Approval, ApprovalEvent, ApprovalEventVerb, ApprovalStatus
    from plane.utils.approval import engine
    from plane.utils.approval.service import current_steps, engine_state, latest_version

    with transaction.atomic():
        approval = Approval.objects.select_for_update().select_related("project").filter(pk=approval_id).first()
        if approval is None or approval.status != ApprovalStatus.IN_APPROVAL:
            return []
        latest = latest_version(approval)
        if latest is None:
            return []
        steps = current_steps(approval)
        state = engine_state(approval, steps=steps, latest=latest)
        available = {step["id"] for step in engine.available_approvals(state["versions"][-1])}
        done = {
            (event.payload.get("step_id"), event.payload.get("due_date"), event.payload.get("version"))
            for event in ApprovalEvent.objects.filter(approval=approval, verb=ApprovalEventVerb.ESCALATED)
        }
        escalated = []
        for step in steps:
            due = step.issue.target_date if step.issue_id else None
            if due is None or str(step.id) not in available or not is_late(due, now, approval.project.timezone):
                continue
            key = escalation_key(step.id, due, latest.number)
            if key in done:
                continue
            ApprovalEvent.objects.create(
                approval=approval,
                version=latest,
                actor=None,
                verb=ApprovalEventVerb.ESCALATED,
                payload={"step_id": key[0], "step_name": step.name, "due_date": key[1], "version": latest.number},
                project_id=approval.project_id,
                workspace_id=approval.workspace_id,
            )
            escalated.append(
                {
                    "id": key[0],
                    "name": step.name,
                    "approver": str(step.approver_id) if step.approver_id else None,
                    "due": key[1],
                    "version": latest.number,
                }
            )
        return escalated
