# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""
Escalation of approval steps after their due date (roadmap step C8c): the beat task finds the late steps and, for each
acceptance, writes the history event ``escalated`` and tells the owners, the approver and the heads of the approver's
department. What counts as late and who is told is in ``plane.utils.approval.escalation``; ``docs/acceptance.md`` has
the rules. The inbox entry and the email log are made like those of ``approval_notification_task``, with no actor.
"""

# Python imports
import logging

# Third party imports
from celery import shared_task

# Django imports
from django.utils import timezone

# Module imports
from plane.bgtasks.approval_notification_task import _issue_data, _remember_web_url
from plane.db.models import (
    Approval,
    EmailNotificationLog,
    Notification,
    UserNotificationPreference,
)
from plane.utils.approval.escalation import (
    candidate_approval_ids,
    department_head_ids,
    escalate_approval,
    escalation_recipients,
)
from plane.utils.approval.notifications import (
    ESCALATED,
    SENDER,
    email_preference_allows,
    owner_ids_of,
    plan_notifications,
)
from plane.utils.exception_logger import log_exception

# The English text of the inbox entry's title; the web app writes the entry in the person's language from the data
TITLE = "The approval step {steps} is past its due date"


def notify_escalations(approval_id, escalated):
    """
    Tell the people the escalated steps (``[{"id", "name", "approver", "due", "version"}]``, as
    ``escalate_approval`` returns them) concern. An inbox entry for each person who may see the work item, and an
    email log for those whose preferences allow it.
    """
    approval = Approval.objects.select_related("issue__state", "issue__project__workspace").get(pk=approval_id)
    issue = approval.issue
    project = issue.project
    owners = owner_ids_of(issue)
    heads = department_head_ids(approval.workspace_id, [step["approver"] for step in escalated if step["approver"]])
    direct = escalation_recipients(escalated, owners, heads)
    step_ids = [step["id"] for step in escalated]
    plan = plan_notifications(
        approval, None, [{"event": ESCALATED, "step_ids": step_ids}], extra_direct={ESCALATED: direct}
    )
    if not plan:
        return 0

    names = {step["id"]: step["name"] for step in escalated}
    version = escalated[0]["version"]
    preferences = {
        str(preference.user_id): preference
        for preference in UserNotificationPreference.objects.filter(
            user_id__in=list(plan), workspace__isnull=True, project__isnull=True
        )
    }
    now = timezone.now().isoformat()
    notifications, email_logs = [], []
    for user_id, entry in plan.items():
        step_names = [names[step_id] for step_id in entry["step_ids"] if step_id in names]
        joined = ", ".join(step_names)
        activity = {
            "id": None,
            "verb": ESCALATED,
            "field": "approval",
            "actor": None,
            "new_value": joined,
            "old_value": "",
            "issue_comment": "",
            "old_identifier": None,
            "new_identifier": None,
        }
        approval_data = {"event": ESCALATED, "version": version, "steps": step_names}
        notifications.append(
            Notification(
                workspace_id=issue.workspace_id,
                project=project,
                sender=SENDER,
                triggered_by=None,
                receiver_id=user_id,
                entity_identifier=issue.id,
                entity_name="issue",
                title=TITLE.format(steps=joined),
                data={"issue": _issue_data(issue, project), "issue_activity": activity, "approval": approval_data},
            )
        )
        if email_preference_allows(preferences.get(user_id), ESCALATED):
            email_logs.append(
                EmailNotificationLog(
                    # the log needs someone who triggered it, and the system has no user: the receiver stands in, and
                    # the email and the digest leave the name out for this event
                    triggered_by_id=user_id,
                    receiver_id=user_id,
                    entity_identifier=issue.id,
                    entity_name="issue",
                    data={
                        "issue": _issue_data(issue, project, with_urls=True),
                        "issue_activity": {**activity, "activity_time": now},
                        "approval": {**approval_data, "comment": ""},
                    },
                )
            )
    Notification.objects.bulk_create(notifications, batch_size=100)
    EmailNotificationLog.objects.bulk_create(email_logs, batch_size=100, ignore_conflicts=True)
    if email_logs:
        _remember_web_url(issue.id)
    return len(notifications)


@shared_task
def escalate_overdue_approval_steps(now=None):
    """
    Escalate the approval steps that are late, once each. Beat runs it every hour; it is safe to run at any time and
    any number of times, since an escalated step has its history event. ``now`` (an aware datetime) is for tests.
    Returns how many steps were escalated.
    """
    now = now or timezone.now()
    total = 0
    try:
        approval_ids = candidate_approval_ids(now)
    except Exception as error:  # noqa: BLE001
        log_exception(error)
        return 0
    for approval_id in approval_ids:
        try:
            escalated = escalate_approval(approval_id, now)
            if not escalated:
                continue
            total += len(escalated)
            notify_escalations(approval_id, escalated)
        except Exception as error:  # noqa: BLE001 - one broken acceptance must not stop the others
            log_exception(error)
            logging.getLogger("plane.worker").error("Escalation of an acceptance failed")
    return total
