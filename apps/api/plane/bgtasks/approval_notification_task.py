# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""
Notifications for the events of an acceptance (roadmap step C5): an inbox entry for each person who is told, and an
email log that the email tasks send at once or, for people on a digest, in the digest. Who is told is decided in
``plane.utils.approval.notifications``; ``docs/acceptance.md`` has the rules.
"""

# Python imports
import logging
import uuid

# Third party imports
from celery import shared_task

# Django imports
from django.conf import settings
from django.utils import timezone

# Module imports
from plane.db.models import (
    Approval,
    ApprovalStep,
    ApprovalVersion,
    CorrectionRequest,
    EmailNotificationLog,
    Notification,
    User,
    UserNotificationPreference,
)
from plane.settings.redis import redis_instance
from plane.utils.approval.notifications import (
    APPROVED,
    CORRECTIONS_ANSWERED,
    CORRECTIONS_REQUESTED,
    DELEGATED,
    RACI,
    SENDER,
    STEP_APPROVED,
    STEP_UNLOCKED,
    VERSION_ADDED,
    VERSION_WITHDRAWN,
    correction_excerpt,
    email_preference_allows,
    plan_notifications,
)
from plane.utils.exception_logger import log_exception
from plane.utils.raci_notifications import SENDER as RACI_SENDER

# The English text of the inbox entry's title; the web app writes the entry in the person's language from the data
TITLES = {
    VERSION_ADDED: "added version {version} for approval",
    STEP_UNLOCKED: "made your step {steps} available for approval",
    STEP_APPROVED: "approved the step {steps}",
    CORRECTIONS_REQUESTED: "requested corrections to version {version}",
    APPROVED: "approved version {version}",
    DELEGATED: "delegated the step {steps} to you",
    CORRECTIONS_ANSWERED: "answered {count} items of the corrections to the previous version, see version {version}",
    VERSION_WITHDRAWN: "withdrew version {version}",
}


def _display_name(user):
    return user.display_name or f"{user.first_name} {user.last_name}".strip() or user.email


def _issue_data(issue, project, with_urls=False):
    data = {
        "id": str(issue.id),
        "name": str(issue.name),
        "identifier": str(project.identifier),
        "sequence_id": issue.sequence_id,
        "state_name": issue.state.name if issue.state else "",
        "state_group": issue.state.group if issue.state else "",
    }
    if with_urls:
        data["project_id"] = str(project.id)
        data["workspace_slug"] = str(project.workspace.slug)
    return data


def _remember_web_url(issue_id):
    """The email task builds its links from the address stored under the work item's ID; a task has no request."""
    try:
        base = settings.WEB_URL or settings.APP_BASE_URL
        if base:
            redis_instance().set(str(issue_id), base, ex=600, nx=True)
    except Exception as error:  # noqa: BLE001
        log_exception(error)


@shared_task
def notify_approval_events(approval_id, actor_id, version_id, events):
    """
    Tell the people an action on an acceptance concerns. ``events`` is ``[{"event", "step_ids", "correction_id"?}]``
    as ``plane.utils.approval.service`` queues them after its transaction committed.
    """
    try:
        approval = Approval.objects.select_related("issue__state", "issue__project__workspace").get(pk=approval_id)
        issue = approval.issue
        project = issue.project
        actor = User.objects.filter(pk=actor_id).first() if actor_id else None
        if actor is None:
            return
        version = ApprovalVersion.objects.filter(pk=version_id).first() if version_id else None
        number = version.number if version is not None else None

        plan = plan_notifications(approval, actor_id, events)
        if not plan:
            return

        step_names = {
            str(step_id): name
            for step_id, name in ApprovalStep.objects.filter(approval=approval).values_list("id", "name")
        }
        # the number of items answered, for the event that carries one (C8b)
        counts = {entry["event"]: entry.get("count") for entry in events if entry.get("count") is not None}
        corrections = {}
        for entry in events:
            if entry.get("correction_id"):
                request = CorrectionRequest.objects.filter(pk=entry["correction_id"]).first()
                corrections[entry["event"]] = correction_excerpt(request.comment) if request else ""

        preferences = {
            str(preference.user_id): preference
            for preference in UserNotificationPreference.objects.filter(
                user_id__in=list(plan), workspace__isnull=True, project__isnull=True
            )
        }
        actor_name = _display_name(actor)
        now = timezone.now().isoformat()
        notifications, email_logs = [], []
        for user_id, entry in plan.items():
            event = entry["event"]
            names = [step_names[step_id] for step_id in entry["step_ids"] if step_id in step_names]
            title = TITLES[event].format(version=number, steps=", ".join(names), count=counts.get(event, 0))
            steps = ", ".join(names)
            # the value the inbox entry shows: the step for step events, the version number for the others
            value = steps if event in (STEP_UNLOCKED, STEP_APPROVED, DELEGATED) else str(number or "")
            activity = {
                "id": str(uuid.uuid4()),
                "verb": event,
                "field": "approval",
                "actor": str(actor.id),
                "new_value": value,
                "old_value": "",
                "issue_comment": "",
                "old_identifier": None,
                "new_identifier": None,
            }
            approval_data = {"event": event, "version": number, "steps": names}
            if event in counts:
                approval_data["count"] = counts[event]
            notifications.append(
                Notification(
                    workspace_id=issue.workspace_id,
                    project=project,
                    sender=RACI_SENDER if entry["source"] == RACI else SENDER,
                    triggered_by=actor,
                    receiver_id=user_id,
                    entity_identifier=issue.id,
                    entity_name="issue",
                    title=f"{actor_name} {title}",
                    data={"issue": _issue_data(issue, project), "issue_activity": activity, "approval": approval_data},
                )
            )
            if email_preference_allows(preferences.get(user_id), event):
                email_logs.append(
                    EmailNotificationLog(
                        triggered_by=actor,
                        receiver_id=user_id,
                        entity_identifier=issue.id,
                        entity_name="issue",
                        data={
                            "issue": _issue_data(issue, project, with_urls=True),
                            "issue_activity": {**activity, "activity_time": now},
                            # the text of a request for corrections goes only to people who can see the work item,
                            # which plan_notifications has made sure of
                            "approval": {**approval_data, "comment": corrections.get(event, "")},
                        },
                    )
                )
        Notification.objects.bulk_create(notifications, batch_size=100)
        EmailNotificationLog.objects.bulk_create(email_logs, batch_size=100, ignore_conflicts=True)
        if email_logs:
            _remember_web_url(issue.id)
    except Exception as e:
        log_exception(e)
        logging.getLogger("plane.worker").error("Acceptance notification failed")
