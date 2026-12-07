# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The task that turns the events of an acceptance into inbox entries and email logs (C5), and the email that
carries them, in the language of the receiver."""

from unittest.mock import patch

import pytest

from plane.bgtasks.approval_notification_task import notify_approval_events
from plane.bgtasks.email_notification_task import send_email_notification
from plane.db.models import (
    Approval,
    ApprovalStep,
    EmailNotificationLog,
    Issue,
    IssueAssignee,
    Notification,
    Profile,
    Project,
    ProjectMember,
    State,
    UserNotificationPreference,
    WorkspaceMember,
)
from plane.tests.factories import UserFactory, WorkspaceFactory

CONFIG = ("localhost", "", "", "25", "0", "0", "noreply@example.com")


@pytest.fixture
def workspace(db):
    return WorkspaceFactory()


@pytest.fixture
def project(workspace):
    project = Project.objects.create(name="Packaging", identifier="PK", workspace=workspace)
    State.objects.create(
        name="Todo", color="#000000", group="unstarted", default=True, project=project, workspace=workspace
    )
    return project


def _member(workspace, project, language="en", **preferences):
    user = UserFactory()
    WorkspaceMember.objects.create(workspace=workspace, member=user, role=15)
    ProjectMember.objects.create(workspace=workspace, project=project, member=user, role=15, is_active=True)
    profile, _ = Profile.objects.get_or_create(user=user)
    profile.language = language
    profile.save()
    if preferences:
        UserNotificationPreference.objects.filter(user=user).update(**preferences)
    return user


@pytest.fixture
def acceptance(workspace, project):
    owner = _member(workspace, project)
    approver = _member(workspace, project, language="pl", property_change=True)
    issue = Issue.objects.create(name="Label artwork", project=project, workspace=workspace)
    IssueAssignee.objects.create(issue=issue, assignee=owner, project=project, workspace=workspace)
    approval = Approval.objects.create(issue=issue, project=project, workspace=workspace)
    step_issue = Issue.objects.create(name="Brand", project=project, workspace=workspace, parent=issue)
    step = ApprovalStep.objects.create(
        issue=step_issue, approval=approval, name="Brand", approver=approver, project=project, workspace=workspace
    )
    return {"approval": approval, "owner": owner, "approver": approver, "step": step, "issue": issue}


@pytest.mark.unit
@pytest.mark.django_db
class TestTheTask:
    def run(self, acceptance, events, actor=None):
        with patch("plane.bgtasks.approval_notification_task.redis_instance"):
            notify_approval_events(
                approval_id=str(acceptance["approval"].id),
                actor_id=str((actor or acceptance["owner"]).id),
                version_id=None,
                events=events,
            )

    def test_an_unlocked_step_is_an_inbox_entry_for_its_approver_and_an_email_log_when_the_preferences_allow(
        self, acceptance
    ):
        self.run(acceptance, [{"event": "step_unlocked", "step_ids": [str(acceptance["step"].id)]}])

        entry = Notification.objects.get(receiver=acceptance["approver"])
        assert entry.sender == "in_app:approval"
        assert entry.entity_name == "issue" and entry.entity_identifier == acceptance["issue"].id
        assert entry.data["issue_activity"]["field"] == "approval"
        assert entry.data["issue_activity"]["new_value"] == "Brand"
        assert entry.data["approval"]["steps"] == ["Brand"]
        log = EmailNotificationLog.objects.get(receiver=acceptance["approver"])
        assert log.data["issue"]["workspace_slug"] == acceptance["issue"].workspace.slug
        assert log.data["issue_activity"]["activity_time"]

    def test_nobody_is_told_when_the_actor_is_the_only_one_concerned(self, acceptance):
        self.run(
            acceptance,
            [{"event": "step_unlocked", "step_ids": [str(acceptance["step"].id)]}],
            actor=acceptance["approver"],
        )

        assert Notification.objects.count() == 0 and EmailNotificationLog.objects.count() == 0

    def test_a_person_who_left_the_project_is_not_told(self, acceptance):
        ProjectMember.objects.filter(member=acceptance["approver"]).update(is_active=False)

        self.run(acceptance, [{"event": "step_unlocked", "step_ids": [str(acceptance["step"].id)]}])

        assert Notification.objects.count() == 0

    def test_a_failure_is_logged_and_does_not_raise(self, acceptance):
        with patch("plane.bgtasks.approval_notification_task.plan_notifications", side_effect=RuntimeError("boom")):
            with patch("plane.bgtasks.approval_notification_task.log_exception") as log:
                self.run(acceptance, [{"event": "approved", "step_ids": []}])

        assert log.call_count == 1


@pytest.mark.unit
@pytest.mark.django_db
class TestTheEmail:
    def send(self, acceptance, receiver, events, mailoutbox):
        """Queue the events, then send the logs of the receiver as the email task does."""
        with patch("plane.bgtasks.approval_notification_task.redis_instance"):
            notify_approval_events(
                approval_id=str(acceptance["approval"].id),
                actor_id=str(acceptance["owner"].id),
                version_id=None,
                events=events,
            )
        logs = list(EmailNotificationLog.objects.filter(receiver=receiver).order_by("created_at"))
        assert logs, "an email log was written"
        notification_data = {str(acceptance["owner"].id): [log.data for log in logs]}
        with (
            patch("plane.bgtasks.email_notification_task.acquire_lock", return_value=True),
            patch("plane.bgtasks.email_notification_task.release_lock"),
            patch("plane.bgtasks.email_notification_task.redis_instance") as redis,
            patch("plane.bgtasks.email_notification_task.get_email_configuration", return_value=CONFIG),
        ):
            redis.return_value.get.return_value = b"http://localhost:3000"
            send_email_notification(
                issue_id=str(acceptance["issue"].id),
                notification_data=notification_data,
                receiver_id=str(receiver.id),
                email_notification_ids=[log.id for log in logs],
            )
        assert len(mailoutbox) == 1
        return mailoutbox[0]

    def test_the_email_is_written_in_the_language_of_the_receiver(self, acceptance, mailoutbox):
        mail = self.send(
            acceptance,
            acceptance["approver"],
            [{"event": "step_unlocked", "step_ids": [str(acceptance["step"].id)]}],
            mailoutbox,
        )

        html = mail.alternatives[0][0]
        assert "Akceptacja" in html
        assert "Twój etap akceptacji" in html and "Brand" in html
        assert mail.to == [acceptance["approver"].email]

    def test_the_text_of_a_request_for_corrections_is_in_the_email(self, acceptance, mailoutbox):
        from plane.db.models import ApprovalVersion, CorrectionRequest

        version = ApprovalVersion.objects.create(
            approval=acceptance["approval"],
            number=1,
            workflow_snapshot=[],
            project=acceptance["issue"].project,
            workspace=acceptance["issue"].workspace,
        )
        correction = CorrectionRequest.objects.create(
            version=version,
            requested_by=acceptance["owner"],
            comment="The barcode\nis cut off",
            project=acceptance["issue"].project,
            workspace=acceptance["issue"].workspace,
        )
        with patch("plane.bgtasks.approval_notification_task.redis_instance"):
            notify_approval_events(
                approval_id=str(acceptance["approval"].id),
                actor_id=str(acceptance["owner"].id),
                version_id=str(version.id),
                events=[{"event": "corrections_requested", "step_ids": [], "correction_id": str(correction.id)}],
            )

        log = EmailNotificationLog.objects.get(receiver=acceptance["approver"])
        assert log.data["approval"] == {
            "event": "corrections_requested",
            "version": 1,
            "steps": [],
            "comment": "The barcode is cut off",
        }
