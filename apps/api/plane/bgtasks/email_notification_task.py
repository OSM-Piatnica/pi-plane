# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# Modified by Okręgowa Spółdzielnia Mleczarska w Piątnicy in 2026.
# See the LICENSE file for details.

import logging
import re
from datetime import datetime, timedelta

from bs4 import BeautifulSoup

# Third party imports
from celery import shared_task
from django.core.mail import EmailMultiAlternatives, get_connection
from django.template.loader import render_to_string

# Django imports
from django.conf import settings
from django.utils import timezone

# Module imports
from plane.db.models import EmailNotificationLog, Issue, User, UserNotificationPreference
from plane.license.utils.instance_value import get_email_configuration
from plane.settings.redis import redis_instance
from plane.utils.email import generate_plain_text_from_html
from plane.utils.email_i18n import user_language
from plane.utils.exception_logger import log_exception


def remove_unwanted_characters(input_text):
    # Remove only control characters and potentially problematic characters for email subjects
    processed_text = re.sub(r"[\x00-\x1F\x7F-\x9F]", "", input_text)
    return processed_text


# acquire and delete redis lock
def acquire_lock(lock_id, expire_time=300):
    redis_client = redis_instance()
    """Attempt to acquire a lock with a specified expiration time."""
    return redis_client.set(lock_id, "true", nx=True, ex=expire_time)


def release_lock(lock_id):
    """Release a lock."""
    redis_client = redis_instance()
    redis_client.delete(lock_id)


def _has_mention(entries):
    return any((entry.get("data") or {}).get("issue_activity", {}).get("field") == "mention" for entry in entries)


def _within_issue_email_cap(receiver_id, issue_id, now):
    """Whether another email may be sent to the receiver for this issue.

    Every stacking run stamps all logs of one email with the same processed_at,
    so distinct processed_at values in the window count the emails sent.
    """
    window_start = now - timedelta(minutes=settings.EMAIL_NOTIFICATION_WINDOW_MINUTES)
    emails_sent = (
        EmailNotificationLog.objects.filter(
            receiver_id=receiver_id,
            entity_identifier=issue_id,
            processed_at__gte=window_start,
        )
        .values("processed_at")
        .distinct()
        .count()
    )
    return emails_sent < settings.EMAIL_NOTIFICATION_MAX_PER_ISSUE


@shared_task
def stack_email_notification():
    # get all email notifications
    email_notifications = EmailNotificationLog.objects.filter(processed_at__isnull=True).order_by("receiver").values()

    # Group the pending logs per receiver and issue, actor-wise:
    # {"receiver_id": {"issue_id": [log, log]}}
    grouped = {}
    for notification in email_notifications:
        grouped.setdefault(str(notification.get("receiver_id")), {}).setdefault(
            notification.get("entity_identifier"), []
        ).append(notification)

    # Receivers on a digest get everything but mentions through stack_email_digests instead
    digest_receivers = {
        str(receiver_id)
        for receiver_id in UserNotificationPreference.objects.filter(
            user_id__in=list(grouped), email_frequency__in=["hourly", "daily"]
        ).values_list("user_id", flat=True)
    }

    now = timezone.now()
    for receiver_id, issues in grouped.items():
        for issue_id, entries in issues.items():
            # Mentions always go through; everything else is capped per issue and
            # stays pending (not dropped) until the window has room again.
            if not _has_mention(entries):
                if receiver_id in digest_receivers or not _within_issue_email_cap(receiver_id, issue_id, now):
                    continue

            # {"actor_id1": [ { data }, { data } ], "actor_id2": [ { data }, { data } ]}
            notification_data = {}
            email_notification_ids = []
            for entry in entries:
                notification_data.setdefault(str(entry.get("triggered_by_id")), []).append(entry.get("data"))
                email_notification_ids.append(entry.get("id"))

            send_email_notification.delay(
                issue_id=issue_id,
                notification_data=notification_data,
                receiver_id=receiver_id,
                email_notification_ids=email_notification_ids,
            )
            # Stamp each email's logs right away so the next issue's cap sees them
            EmailNotificationLog.objects.filter(pk__in=email_notification_ids).update(processed_at=now)


def create_payload(notification_data):
    # return format {"actor_id":  { "key": { "old_value": [], "new_value": [] } }}
    data = {}
    for actor_id, changes in notification_data.items():
        for change in changes:
            issue_activity = change.get("issue_activity")
            if issue_activity:  # Ensure issue_activity is not None
                field = issue_activity.get("field")
                old_value = str(issue_activity.get("old_value"))
                new_value = str(issue_activity.get("new_value"))

                # Append old_value if it's not empty and not already in the list
                if old_value:
                    (
                        data.setdefault(actor_id, {})
                        .setdefault(field, {})
                        .setdefault("old_value", [])
                        .append(old_value)
                        if old_value not in data.setdefault(actor_id, {}).setdefault(field, {}).get("old_value", [])
                        else None
                    )

                # Append new_value if it's not empty and not already in the list
                if new_value:
                    (
                        data.setdefault(actor_id, {})
                        .setdefault(field, {})
                        .setdefault("new_value", [])
                        .append(new_value)
                        if new_value not in data.setdefault(actor_id, {}).setdefault(field, {}).get("new_value", [])
                        else None
                    )

                if not data.get(actor_id, {}).get("activity_time", False):
                    data[actor_id]["activity_time"] = str(
                        datetime.fromisoformat(issue_activity.get("activity_time").rstrip("Z")).strftime(
                            "%Y-%m-%d %H:%M:%S"
                        )
                    )

    return data


def approval_updates(notification_data, base_api):
    """
    The acceptance events among the changes of an email (roadmap step C5), one entry each:
    ``{"key": "approval_updates.<event>", "actor_detail", "version", "step", "comment"}``. The text is written by the
    template, in the receiver's language.
    """
    updates = []
    for actor_id, changes in notification_data.items():
        for change in changes:
            approval = change.get("approval")
            if not approval:
                continue
            actor = User.objects.filter(pk=actor_id).first()
            updates.append(
                {
                    "key": f"approval_updates.{approval.get('event')}",
                    "actor_detail": {
                        "avatar_url": f"{base_api}{actor.avatar_url}" if actor else "",
                        "first_name": actor.first_name if actor else "",
                        "last_name": actor.last_name if actor else "",
                    },
                    "actor_name": (
                        (actor.display_name or f"{actor.first_name} {actor.last_name}".strip()) if actor else ""
                    ),
                    "version": approval.get("version") or "",
                    "step": ", ".join(approval.get("steps") or []),
                    "count": approval.get("count") or "",
                    "comment": approval.get("comment") or "",
                }
            )
    return updates


def process_mention(mention_component):
    soup = BeautifulSoup(mention_component, "html.parser")
    mentions = soup.find_all("mention-component")
    for mention in mentions:
        user_id = mention["entity_identifier"]
        user = User.objects.get(pk=user_id)
        user_name = user.display_name
        highlighted_name = f"@{user_name}"
        mention.replace_with(highlighted_name)
    return str(soup)


def process_html_content(content):
    if content is None:
        return None
    processed_content_list = []
    for html_content in content:
        processed_content = process_mention(html_content)
        processed_content_list.append(processed_content)
    return processed_content_list


@shared_task
def send_email_notification(issue_id, notification_data, receiver_id, email_notification_ids):
    # Convert UUIDs to a sorted, concatenated string
    sorted_ids = sorted(email_notification_ids)
    ids_str = "_".join(str(id) for id in sorted_ids)
    lock_id = f"send_email_notif_{issue_id}_{receiver_id}_{ids_str}"

    # acquire the lock for sending emails
    try:
        if acquire_lock(lock_id=lock_id):
            # get the redis instance
            ri = redis_instance()
            base_api = ri.get(str(issue_id)).decode() if ri.get(str(issue_id)) else None

            # Skip if base api is not present
            if not base_api:
                return

            approvals = approval_updates(notification_data, base_api)
            data = create_payload(notification_data=notification_data)

            # Get email configurations
            (
                EMAIL_HOST,
                EMAIL_HOST_USER,
                EMAIL_HOST_PASSWORD,
                EMAIL_PORT,
                EMAIL_USE_TLS,
                EMAIL_USE_SSL,
                EMAIL_FROM,
            ) = get_email_configuration()

            receiver = User.objects.get(pk=receiver_id)
            issue = Issue.objects.get(pk=issue_id)
            template_data = []
            total_changes = 0
            comments = []
            actors_involved = []
            for actor_id, changes in data.items():
                actor = User.objects.get(pk=actor_id)
                # Only an avatar uploaded to this instance; the avatar text field never becomes an image address
                avatar_path = actor.avatar_asset.asset_url if actor.avatar_asset else None
                actor_avatar_url = f"{base_api}{avatar_path}" if avatar_path else ""
                total_changes = total_changes + len(changes)
                comment = changes.pop("comment", False)
                mention = changes.pop("mention", False)
                # acceptance events are written from `approvals`, not as a property change
                changes.pop("approval", None)
                actors_involved.append(actor_id)
                if comment:
                    comments.append(
                        {
                            "actor_comments": comment,
                            "actor_detail": {
                                "avatar_url": actor_avatar_url,
                                "first_name": actor.first_name,
                                "last_name": actor.last_name,
                            },
                        }
                    )
                if mention:
                    mention["new_value"] = process_html_content(mention.get("new_value"))
                    mention["old_value"] = process_html_content(mention.get("old_value"))
                    comments.append(
                        {
                            "actor_comments": mention,
                            "actor_detail": {
                                "avatar_url": actor_avatar_url,
                                "first_name": actor.first_name,
                                "last_name": actor.last_name,
                            },
                        }
                    )
                activity_time = changes.pop("activity_time")
                # Parse the input string into a datetime object
                formatted_time = datetime.strptime(activity_time, "%Y-%m-%d %H:%M:%S").strftime("%H:%M %p")

                if changes:
                    template_data.append(
                        {
                            "actor_detail": {
                                "avatar_url": actor_avatar_url,
                                "first_name": actor.first_name,
                                "last_name": actor.last_name,
                            },
                            "changes": changes,
                            "issue_details": {
                                "name": issue.name,
                                "identifier": f"{issue.project.identifier}-{issue.sequence_id}",
                            },
                            "activity_time": str(formatted_time),
                        }
                    )

            # the name the summary line names: the first actor with property changes, else the first commenter
            # (an escalation is an event of the system: with nothing else in the email there is no one to name)
            lead = (
                (template_data[0] if template_data else comments[0])["actor_detail"]
                if (template_data or comments)
                else (
                    approvals[0]["actor_detail"]
                    if approvals and any(a["key"] != "approval_updates.escalated" for a in approvals)
                    else {}
                )
            )
            lead_actor = f"{lead.get('first_name', '')} {lead.get('last_name', '')}".strip()

            # Send the mail
            subject = f"{issue.project.identifier}-{issue.sequence_id} {remove_unwanted_characters(issue.name)}"
            context = {
                "email_language": user_language(receiver),
                "lead_actor": lead_actor,
                "data": template_data,
                "actors_involved": len(set(actors_involved)),
                "issue": {
                    "issue_identifier": f"{str(issue.project.identifier)}-{str(issue.sequence_id)}",
                    "name": issue.name,
                    "issue_url": f"{base_api}/{str(issue.project.workspace.slug)}/projects/{str(issue.project.id)}/issues/{str(issue.id)}",  # noqa: E501
                },
                "receiver": {"email": receiver.email},
                "issue_url": f"{base_api}/{str(issue.project.workspace.slug)}/projects/{str(issue.project.id)}/issues/{str(issue.id)}",  # noqa: E501
                "project_url": f"{base_api}/{str(issue.project.workspace.slug)}/projects/{str(issue.project.id)}/issues/",  # noqa: E501
                "workspace": str(issue.project.workspace.slug),
                "project": str(issue.project.name),
                "user_preference": f"{base_api}/{str(issue.project.workspace.slug)}/settings/account/notifications/",
                "comments": comments,
                "approvals": approvals,
                "entity_type": "issue",
            }
            html_content = render_to_string("emails/notifications/issue-updates.html", context)
            text_content = generate_plain_text_from_html(html_content)

            try:
                connection = get_connection(
                    host=EMAIL_HOST,
                    port=int(EMAIL_PORT),
                    username=EMAIL_HOST_USER,
                    password=EMAIL_HOST_PASSWORD,
                    use_tls=EMAIL_USE_TLS == "1",
                    use_ssl=EMAIL_USE_SSL == "1",
                )

                msg = EmailMultiAlternatives(
                    subject=subject,
                    body=text_content,
                    from_email=EMAIL_FROM,
                    to=[receiver.email],
                    connection=connection,
                )
                msg.attach_alternative(html_content, "text/html")
                msg.send()
                logging.getLogger("plane.worker").info("Email Sent Successfully")

                # Update the logs
                EmailNotificationLog.objects.filter(pk__in=email_notification_ids).update(sent_at=timezone.now())

                # release the lock
                release_lock(lock_id=lock_id)
                return
            except Exception as e:
                log_exception(e)
                # release the lock
                release_lock(lock_id=lock_id)
                return
        else:
            logging.getLogger("plane.worker").info("Duplicate email received skipping")
            return
    except (Issue.DoesNotExist, User.DoesNotExist):
        release_lock(lock_id=lock_id)
        return
    except Exception as e:
        log_exception(e)
        release_lock(lock_id=lock_id)
        return
