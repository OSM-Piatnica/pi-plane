# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""A work item ticked off in Microsoft To Do is moved to a done state in Pi-Plane, as the person who ticked it off.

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

from plane.db.models import ProjectMember, State, StateGroup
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


def complete_as(user, issue):
    """Move ``issue`` to the project's done state as ``user``; what happened, as an Outcome."""
    from plane.api.serializers import IssueSerializer
    from plane.bgtasks.issue_activities_task import issue_activity
    from plane.bgtasks.webhook_task import model_activity
    from plane.utils.serializers import writable_data
    from plane.utils.work_item_edit_rule import unchangeable_issue_ids

    if issue.state is not None and issue.state.group == StateGroup.COMPLETED.value:
        return Outcome.DONE
    state = done_state(issue.project_id)
    if state is None:
        return Outcome.REFUSED
    if not ProjectMember.objects.filter(
        project_id=issue.project_id, member=user, is_active=True, role__in=EDITOR_ROLES
    ).exists():
        return Outcome.REFUSED
    if unchangeable_issue_ids(user, issue.project_id, [issue.id]):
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

    data = {"state": str(state.id)}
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
            logger.info("Microsoft To Do: closing a work item needs a confirmation (%s)", type(exc).__name__)
            return Outcome.REFUSED
        if not valid:
            # Only the fields that refused, never their messages (they may name work items)
            logger.info("Microsoft To Do: closing a work item refused (%s)", ", ".join(sorted(serializer.errors)))
            return Outcome.REFUSED
        serializer.save()
        issue.refresh_from_db()
        if issue.state_id != state.id:
            return Outcome.REFUSED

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
    return Outcome.DONE
