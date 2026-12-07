# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""
Who hears about what in an acceptance (roadmap step C5). See ``docs/acceptance.md``.

The acceptance service calls ``queue_approval_notifications`` where it writes its events; the task
``plane.bgtasks.approval_notification_task`` runs after the transaction has committed and uses ``plan_notifications``
here to decide the recipients.

Events and their direct recipients (the person who made the change is never told):

* ``version_added``: the approvers of the steps that need approval on the new version;
* ``step_unlocked``: the approver of a step the last decision made available;
* ``corrections_requested``: the owners of the acceptance and every approver;
* ``approved``: the owners, every approver and the subscribers of the work item;
* ``step_approved``: nobody directly (the next approver hears ``step_unlocked``);
* ``delegated`` (C8a): the new approver of the step. The person who handed it over is never told (the history has it),
  and no department hears about it.
* ``corrections_answered`` (C8b): the approvers of the steps that need approval on the latest version, who see the
  owner's answers next to it;
* ``version_withdrawn`` (C8b): the approvers of the steps that needed approval on the version, who were told about it.
* ``escalated`` (C8c): the owners, the approver of the late step and the heads of the approver's department, as
  ``plane.utils.approval.escalation`` works them out; it is an event of the system, so nobody is the actor.

The owners are the assignees of the acceptance work item, directly or through a group. On top of them the people of
the departments with a RACI role on the work item hear about the events the workspace's matrix gives their role
(``approval_requested`` for ``version_added``, ``approval_decided`` for ``step_approved``,
``corrections_requested`` and ``approved``, the last also ``completed``), as D3 prepared it. ``step_unlocked`` is
addressed to the approver of the step and reaches no department.

Nobody is told twice for one action: a person gets the one event of highest priority, and nobody who cannot see the
work item is told anything (a guest who sees only the work items they created still hears about an acceptance they
approve or own, as the acceptance endpoints allow).

The functions without a database come first; ``plan_notifications`` is the part that reads it.
"""

from __future__ import annotations

from collections import defaultdict

from django.db import transaction

from plane.utils.exception_logger import log_exception

VERSION_ADDED = "version_added"
STEP_UNLOCKED = "step_unlocked"
STEP_APPROVED = "step_approved"
CORRECTIONS_REQUESTED = "corrections_requested"
APPROVED = "approved"
DELEGATED = "delegated"
# C8b: the owner answered the items of a request for corrections; a version sent by mistake was withdrawn
CORRECTIONS_ANSWERED = "corrections_answered"
VERSION_WITHDRAWN = "version_withdrawn"
ESCALATED = "escalated"

# A person who qualifies for several events of one action hears about the first of these
EVENT_PRIORITY = (
    APPROVED,
    CORRECTIONS_REQUESTED,
    VERSION_ADDED,
    VERSION_WITHDRAWN,
    CORRECTIONS_ANSWERED,
    STEP_UNLOCKED,
    DELEGATED,
    STEP_APPROVED,
    ESCALATED,
)

DIRECT = "direct"
RACI = "raci"

SENDER = "in_app:approval"

GUEST_ROLE = 5
ADMIN_ROLE = 20

# The RACI events (plane.utils.raci_notifications) each acceptance event stands for. ``step_unlocked`` is a message to
# the approver of the step ("your step is available") and has no RACI counterpart.
RACI_EVENTS = {
    VERSION_ADDED: ("approval_requested",),
    STEP_UNLOCKED: (),
    DELEGATED: (),
    STEP_APPROVED: ("approval_decided",),
    CORRECTIONS_REQUESTED: ("approval_decided",),
    APPROVED: ("approval_decided", "completed"),
    CORRECTIONS_ANSWERED: (),
    VERSION_WITHDRAWN: (),
    ESCALATED: (),
}

# The longest part of a request for corrections that goes into an email
MAX_COMMENT_IN_EMAIL = 500


def direct_recipients(event, *, owner_ids, approver_by_step, step_ids=(), subscriber_ids=()):
    """
    ``{user id: [step ids]}``: the people an event is addressed to, before the actor and visibility are applied.

    ``approver_by_step`` is ``{step id: approver id}`` of the whole workflow; ``step_ids`` the steps the event is
    about (needing approval on a new version, or newly unlocked).
    """
    found = defaultdict(list)
    if event in (VERSION_ADDED, STEP_UNLOCKED, DELEGATED, VERSION_WITHDRAWN, CORRECTIONS_ANSWERED):
        for step_id in step_ids:
            approver = approver_by_step.get(str(step_id))
            if approver is not None:
                found[str(approver)].append(str(step_id))
    elif event == CORRECTIONS_REQUESTED:
        for user_id in (*owner_ids, *approver_by_step.values()):
            found[str(user_id)]
    elif event == APPROVED:
        for user_id in (*owner_ids, *approver_by_step.values(), *subscriber_ids):
            found[str(user_id)]
    return dict(found)


def visible_user_ids(candidates, *, restricted_guest_ids, workspace_admin_ids, creator_id, participant_ids):
    """
    Who of the candidates can see the acceptance work item.

    A project guest of a project that does not show everything to guests (``restricted_guest_ids``) sees only the
    work items they created, and the acceptances they approve or own (``participant_ids``); active workspace admins
    see everything.
    """
    restricted = {str(user_id) for user_id in restricted_guest_ids}
    exempt = {str(user_id) for user_id in workspace_admin_ids} | {str(user_id) for user_id in participant_ids}
    if creator_id is not None:
        exempt.add(str(creator_id))
    return {str(user_id) for user_id in candidates if str(user_id) not in restricted or str(user_id) in exempt}


def merge_events(direct, raci, event_steps, actor_id=None):
    """
    ``{user id: (event, source, [step ids])}``: the one event each person is told about.

    ``direct`` is ``{event: {user id: [step ids]}}``, ``raci`` ``{event: {user id}}`` and ``event_steps``
    ``{event: [step ids]}`` (the steps a RACI recipient is told about). A person who qualifies for several events
    hears the one of highest priority, and one who is addressed directly is told as such, not as a RACI role. The
    actor is told nothing.
    """
    merged = {}
    for event in EVENT_PRIORITY:
        for user_id, step_ids in direct.get(event, {}).items():
            merged.setdefault(str(user_id), (event, DIRECT, list(step_ids)))
        for user_id in raci.get(event, ()):
            merged.setdefault(str(user_id), (event, RACI, list(event_steps.get(event, []))))
    if actor_id is not None:
        merged.pop(str(actor_id), None)
    return merged


def correction_excerpt(comment):
    """The request for corrections as it goes into an email: one line of text, cut at ``MAX_COMMENT_IN_EMAIL``."""
    text = " ".join(str(comment or "").split())
    return text if len(text) <= MAX_COMMENT_IN_EMAIL else text[: MAX_COMMENT_IN_EMAIL - 1].rstrip() + "…"


def email_preference_allows(preference, event):
    """
    Whether an email may be sent to a person with these notification preferences (as for any work item update:
    nothing is sent to someone who switched the matching kinds off). Acceptance events are updates to the work item
    that follow its progress, so they come with "property changes" or "state changes"; the approval of a version also
    with "work item completed", as the state moves to the completed group.
    """
    if preference is None:
        return False
    if event == APPROVED and preference.issue_completed:
        return True
    return bool(preference.property_change or preference.state_change)


# --- The database --------------------------------------------------------------------------------------------------


def owner_ids_of(issue):
    """The assignees of the acceptance work item, directly or through a group."""
    from plane.db.models import IssueAssignee, IssueGroupAssignee
    from plane.utils.user_groups import member_user_ids

    owners = {
        str(user_id)
        for user_id in IssueAssignee.objects.filter(issue=issue, deleted_at__isnull=True).values_list(
            "assignee_id", flat=True
        )
    }
    group_ids = list(
        IssueGroupAssignee.objects.filter(issue=issue, deleted_at__isnull=True).values_list("group_id", flat=True)
    )
    if group_ids:
        owners |= {str(user_id) for user_id in member_user_ids(issue.workspace_id, group_ids)}
    return owners


def plan_notifications(approval, actor_id, events, extra_direct=None):
    """
    ``{user id: {"event", "source", "step_ids"}}``: who is told what about the events of one action on an acceptance.

    ``events`` is ``[{"event": ..., "step_ids": [...]}]`` as the service queues them. Only active members of the
    project who can see the work item, and are active people, are in the result.

    ``extra_direct`` is ``{event: {user id: [step ids]}}``: recipients an event brings with it that
    ``direct_recipients`` does not work out (the escalation, C8c).
    """
    from plane.db.models import (
        ApprovalStep,
        IssueSubscriber,
        ProjectMember,
        User,
        WorkspaceMember,
    )
    from plane.utils.raci_notifications import raci_recipient_ids

    issue = approval.issue
    steps = list(
        ApprovalStep.objects.filter(approval=approval, issue__deleted_at__isnull=True).values("id", "approver_id")
    )
    approver_by_step = {str(step["id"]): str(step["approver_id"]) for step in steps if step["approver_id"]}
    owners = owner_ids_of(issue)
    subscribers = {
        str(user_id)
        for user_id in IssueSubscriber.objects.filter(issue=issue, deleted_at__isnull=True).values_list(
            "subscriber_id", flat=True
        )
    }

    direct = {}
    raci = {}
    steps_by_event = {}
    for entry in events:
        event = entry["event"]
        step_ids = [str(step_id) for step_id in entry.get("step_ids", [])]
        steps_by_event[event] = step_ids
        direct[event] = direct_recipients(
            event,
            owner_ids=owners,
            approver_by_step=approver_by_step,
            step_ids=step_ids,
            subscriber_ids=subscribers,
        )
        found = set()
        for raci_event in RACI_EVENTS.get(event, ()):
            found |= {str(user_id) for user_id in raci_recipient_ids(issue, raci_event, exclude=[actor_id])}
        raci[event] = found

    for event, found in (extra_direct or {}).items():
        direct[event] = found
        steps_by_event.setdefault(event, [])

    merged = merge_events(direct, raci, steps_by_event, actor_id)
    if not merged:
        return {}

    # only active people who are active members of the project, and can see the work item
    members = {
        str(member_id): role
        for member_id, role in ProjectMember.objects.filter(
            project_id=approval.project_id, member_id__in=list(merged), is_active=True
        ).values_list("member_id", "role")
    }
    active = {
        str(user_id)
        for user_id in User.objects.filter(pk__in=list(members), is_active=True, is_bot=False).values_list(
            "id", flat=True
        )
    }
    candidates = [user_id for user_id in merged if user_id in members and user_id in active]
    restricted = {user_id for user_id in candidates if members[user_id] == GUEST_ROLE}
    restricted_guest_ids = set()
    if restricted and not issue.project.guest_view_all_features:
        restricted_guest_ids = restricted
    workspace_admin_ids = {
        str(user_id)
        for user_id in WorkspaceMember.objects.filter(
            workspace_id=approval.workspace_id,
            member_id__in=list(restricted_guest_ids),
            role=ADMIN_ROLE,
            is_active=True,
        ).values_list("member_id", flat=True)
    }
    participants = owners | set(approver_by_step.values())
    visible = visible_user_ids(
        candidates,
        restricted_guest_ids=restricted_guest_ids,
        workspace_admin_ids=workspace_admin_ids,
        creator_id=issue.created_by_id,
        participant_ids=participants,
    )
    return {
        user_id: {"event": event, "source": source, "step_ids": step_ids}
        for user_id, (event, source, step_ids) in merged.items()
        if user_id in visible
    }


# --- The hook ------------------------------------------------------------------------------------------------------


def queue_approval_notifications(approval, actor, version, events):
    """
    Tell the task what happened, once the transaction of the acceptance service has committed (never inside the row
    lock it takes). A failure to queue is logged and never fails the change that was made.
    """
    payload = {
        "approval_id": str(approval.id),
        "actor_id": str(actor.id) if actor is not None and getattr(actor, "id", None) else None,
        "version_id": str(version.id) if version is not None else None,
        "events": events,
    }

    def send():
        try:
            from plane.bgtasks.approval_notification_task import notify_approval_events

            notify_approval_events.delay(**payload)
        except Exception as error:  # noqa: BLE001 - a broker that is down must not undo an approval
            log_exception(error)

    transaction.on_commit(send)
