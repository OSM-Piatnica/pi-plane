# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""What the person does in Microsoft To Do, made in Pi-Plane as them: a work item ticked off is moved to a done
state, a due date changed there becomes the work item's finish or due date, and a task they add to a Pi-Plane list
becomes a work item of that project, assigned to them.

The change goes through the same serializer as the public API, signed in as the person (``crum.impersonate``), so
every rule of Pi-Plane applies as if they had clicked it themselves: their role in the project, the workflow of the
project (a transition that needs an approval asks for one, as in the app), the rule that only assignees may change a
work item, the parent and blocked-by rules. The history shows the person.
"""

import json
import logging
from enum import Enum

from crum import impersonate
from django.conf import settings
from django.core.serializers.json import DjangoJSONEncoder
from django.utils import timezone

from plane.db.models import Issue, ProjectMember, State, StateGroup
from plane.utils.workflow import get_pending_approval, request_approval, validate_state_transition

logger = logging.getLogger("plane.worker")

# Guests may not change work items (as in the app)
EDITOR_ROLES = (15, 20)


class Outcome(Enum):
    DONE = "done"  # the work item is in a done state now
    APPROVAL_REQUESTED = "approval_requested"  # the workflow asks for an approval first; it was requested
    REFUSED = "refused"  # a rule of Pi-Plane does not let the person close it


def done_state(project_id):
    """The state a ticked-off work item goes to: the first of the project's states of the Completed group."""
    return (
        State.objects.filter(project_id=project_id, group=StateGroup.COMPLETED.value)
        .order_by("sequence", "created_at")
        .first()
    )


# Where a work item made from a To Do task came from (the task's id is its external_id): never made twice
EXTERNAL_SOURCE = "microsoft_todo"
MAX_NAME = 255


def _is_editor(user, project_id):
    return ProjectMember.objects.filter(
        project_id=project_id, member=user, is_active=True, role__in=EDITOR_ROLES
    ).exists()


def create_as(user, project, task_id, *, name, priority="none", target_date=None):
    """A work item in ``project`` made from the To Do task ``task_id``, as ``user`` and assigned to them; None when
    Pi-Plane does not take it (a guest, a rule). Made once: a second call returns the same work item."""
    from plane.api.serializers import IssueSerializer
    from plane.bgtasks.issue_activities_task import issue_activity
    from plane.bgtasks.webhook_task import model_activity

    existing = Issue.issue_objects.filter(
        project_id=project.id, external_source=EXTERNAL_SOURCE, external_id=task_id
    ).first()
    if existing is not None:
        return existing
    name = (name or "").strip()[:MAX_NAME]
    if not name or not _is_editor(user, project.id):
        return None

    data = {
        "name": name,
        "priority": priority,
        "assignees": [str(user.id)],
        "external_source": EXTERNAL_SOURCE,
        "external_id": task_id,
    }
    if target_date:
        data["target_date"] = target_date.isoformat()
    with impersonate(user):
        serializer = IssueSerializer(
            data=data,
            context={
                "project_id": project.id,
                "workspace_id": project.workspace_id,
                "default_assignee_id": project.default_assignee_id,
            },
        )
        try:
            valid = serializer.is_valid()
        except Exception as exc:  # noqa: BLE001 - an offer to confirm something is a refusal here
            logger.info("Microsoft To Do: making a work item needs a confirmation (%s)", type(exc).__name__)
            return None
        if not valid:
            logger.info("Microsoft To Do: making a work item refused (%s)", ", ".join(sorted(serializer.errors)))
            return None
        issue = serializer.save()
        origin = settings.WEB_URL or ""
        issue_activity.delay(
            type="issue.activity.created",
            requested_data=json.dumps(data, cls=DjangoJSONEncoder),
            actor_id=str(user.id),
            issue_id=str(issue.id),
            project_id=str(project.id),
            current_instance=None,
            epoch=int(timezone.now().timestamp()),
            notification=True,
            origin=origin,
        )
        model_activity.delay(
            model_name="issue",
            model_id=str(issue.id),
            requested_data=data,
            current_instance=None,
            actor_id=user.id,
            slug=project.workspace.slug,
            origin=origin,
        )
    return issue


def _may_change(user, issue):
    """Whether ``user`` may change ``issue`` at all: an editor of its project, not held back by the edit rule."""
    from plane.utils.work_item_edit_rule import unchangeable_issue_ids

    if not _is_editor(user, issue.project_id):
        return False
    return not unchangeable_issue_ids(user, issue.project_id, [issue.id])


def complete_as(user, issue):
    """Move ``issue`` to the project's done state as ``user``; what happened, as an Outcome."""
    if issue.state is not None and issue.state.group == StateGroup.COMPLETED.value:
        return Outcome.DONE
    state = done_state(issue.project_id)
    if state is None:
        return Outcome.REFUSED
    if not _may_change(user, issue):
        return Outcome.REFUSED
    if get_pending_approval(issue):
        return Outcome.APPROVAL_REQUESTED

    # The public API serializer leaves the workflow to its callers, as the app's serializer does not
    transition = validate_state_transition(issue, issue.state_id, state.id, user.id)
    if not transition.allowed:
        if transition.needs_approval and transition.flow:
            with impersonate(user):
                request_approval(issue, transition.flow, user.id)
            return Outcome.APPROVAL_REQUESTED
        return Outcome.APPROVAL_REQUESTED if transition.pending_approval else Outcome.REFUSED

    if not _save_as(user, issue, {"state": str(state.id)}, "closing"):
        return Outcome.REFUSED
    return Outcome.DONE if issue.state_id == state.id else Outcome.REFUSED


# The work item fields a due date from To Do can go to (see sync.build_task)
DUE_FIELDS = ("finish_date", "target_date")


def set_due_as(user, issue, field, day):
    """Set ``issue``'s ``field`` (finish or due date) to ``day`` (None clears it) as ``user``; an Outcome."""
    if field not in DUE_FIELDS:
        raise ValueError(field)
    if getattr(issue, field) == day:
        return Outcome.DONE
    if not _may_change(user, issue):
        return Outcome.REFUSED
    if not _save_as(user, issue, {field: day.isoformat() if day else None}, "changing a date of"):
        return Outcome.REFUSED
    return Outcome.DONE if getattr(issue, field) == day else Outcome.REFUSED


def _save_as(user, issue, data, doing):
    """Save ``data`` on ``issue`` through the public API serializer as ``user``, with history and webhooks; whether
    Pi-Plane took it. ``issue`` is read again afterwards."""
    from plane.api.serializers import IssueSerializer
    from plane.bgtasks.issue_activities_task import issue_activity
    from plane.bgtasks.webhook_task import model_activity
    from plane.utils.serializers import writable_data

    with impersonate(user):
        current_instance = json.dumps(IssueSerializer(issue).data, cls=DjangoJSONEncoder)
        serializer = IssueSerializer(
            issue,
            data=data,
            context={"project_id": issue.project_id, "workspace_id": issue.workspace_id},
            partial=True,
        )
        try:
            valid = serializer.is_valid()
        except Exception as exc:  # noqa: BLE001 - an offer to confirm (reopen parents, move dates) is a refusal here
            logger.info("Microsoft To Do: %s a work item needs a confirmation (%s)", doing, type(exc).__name__)
            return False
        if not valid:
            # Only the fields that refused, never their messages (they may name work items)
            logger.info("Microsoft To Do: %s a work item refused (%s)", doing, ", ".join(sorted(serializer.errors)))
            return False
        serializer.save()
        issue.refresh_from_db()

        accepted = writable_data(serializer, data)
        origin = settings.WEB_URL or ""
        issue_activity.delay(
            type="issue.activity.updated",
            requested_data=json.dumps(accepted, cls=DjangoJSONEncoder),
            actor_id=str(user.id),
            issue_id=str(issue.id),
            project_id=str(issue.project_id),
            current_instance=current_instance,
            epoch=int(timezone.now().timestamp()),
            notification=True,
            origin=origin,
        )
        model_activity.delay(
            model_name="issue",
            model_id=str(issue.id),
            requested_data=accepted,
            current_instance=current_instance,
            actor_id=user.id,
            slug=issue.workspace.slug,
            origin=origin,
        )
    return True
