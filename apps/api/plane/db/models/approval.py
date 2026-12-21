# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""
Acceptance of a document (roadmap step C1): a work item of kind ``approval`` owns an ``Approval``; each approval step
is a sub-item of kind ``review`` with an ``ApprovalStep``; every document version sent for approval is an
``ApprovalVersion`` with its own copy of the workflow and its own decisions. The rules are those of the Studio
opakowań prototype, in ``plane.utils.approval.engine``; see ``docs/acceptance.md``.
"""

from django.conf import settings
from django.db import models
from django.db.models import Q

from .project import ProjectBaseModel


class ApprovalStatus(models.TextChoices):
    """The status of an acceptance; the engine maps it onto the state group of the work item."""

    PREPARATION = "preparation", "Preparation"
    IN_APPROVAL = "in_approval", "In approval"
    CORRECTIONS_REQUESTED = "corrections_requested", "Corrections requested"
    APPROVED = "approved", "Approved"


class ApprovalUnlockMode(models.TextChoices):
    """When a step can be approved."""

    # After all earlier steps
    SEQUENTIAL = "sequential", "After all earlier steps"
    # After the steps in ``depends_on``; none means from the start
    CUSTOM = "custom", "After selected steps"
    # From the start; still required for completion
    ALWAYS = "always", "Always available"


class Approval(ProjectBaseModel):
    """The acceptance of one work item of kind ``approval``: one document, reviewed in successive versions."""

    issue = models.OneToOneField("db.Issue", on_delete=models.CASCADE, related_name="approval")
    # Set by the first version; every later version is a version of the same document
    document = models.ForeignKey(
        "db.Document", on_delete=models.SET_NULL, null=True, blank=True, related_name="approvals"
    )
    status = models.CharField(max_length=30, choices=ApprovalStatus.choices, default=ApprovalStatus.PREPARATION)
    current_version = models.ForeignKey(
        "db.ApprovalVersion", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        verbose_name = "Approval"
        verbose_name_plural = "Approvals"
        db_table = "approvals"
        ordering = ("-created_at",)

    def __str__(self):
        return f"{self.issue_id}: {self.status}"


class ApprovalStep(ProjectBaseModel):
    """
    One step of the workflow of an acceptance, as it is now. Its sub-item (``issue``, of kind ``review``) is assigned
    to the approver, and its due date is the sub-item's ``target_date``.
    """

    issue = models.OneToOneField("db.Issue", on_delete=models.CASCADE, related_name="approval_step")
    approval = models.ForeignKey(Approval, on_delete=models.CASCADE, related_name="steps")
    name = models.CharField(max_length=255)
    approver = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="approval_steps"
    )
    sort_order = models.FloatField(default=65535)
    unlock_mode = models.CharField(
        max_length=20, choices=ApprovalUnlockMode.choices, default=ApprovalUnlockMode.SEQUENTIAL
    )
    # Only read with unlock mode "custom"
    depends_on = models.ManyToManyField("self", symmetrical=False, blank=True, related_name="dependants")
    restart_on_new_version = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Approval Step"
        verbose_name_plural = "Approval Steps"
        db_table = "approval_steps"
        ordering = ("approval", "sort_order")

    def __str__(self):
        return self.name


class ApprovalVersion(ProjectBaseModel):
    """
    One version of the document sent for approval. ``workflow_snapshot`` is the workflow as it applies to this
    version (the engine's step shape); only the latest version changes with the workflow, older ones are read-only.
    """

    approval = models.ForeignKey(Approval, on_delete=models.CASCADE, related_name="versions")
    number = models.PositiveIntegerField()
    document_version = models.ForeignKey(
        "db.DocumentVersion", on_delete=models.SET_NULL, null=True, blank=True, related_name="approval_versions"
    )
    workflow_snapshot = models.JSONField(default=list)
    review_blocked = models.BooleanField(default=False)
    approved_at = models.DateTimeField(null=True, blank=True)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    # C8b: a version sent by mistake is withdrawn, not deleted. It keeps its number and stays in the history, and the
    # acceptance goes back to the version before it.
    withdrawn_at = models.DateTimeField(null=True, blank=True)
    withdrawn_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    # A file that must not be kept (the wrong client's, something compromising) is removed from the store; the version
    # stays in the history as a marker with its number, who removed it and why, and (when it was decided on) the
    # decisions. A removed version is also withdrawn, so the acceptance is back to the version before it.
    file_removed_at = models.DateTimeField(null=True, blank=True)
    file_removed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    file_removal_reason = models.TextField(blank=True, default="")

    class Meta:
        verbose_name = "Approval Version"
        verbose_name_plural = "Approval Versions"
        db_table = "approval_versions"
        ordering = ("approval", "number")
        constraints = [
            models.UniqueConstraint(
                fields=["approval", "number"],
                condition=Q(deleted_at__isnull=True),
                name="approval_version_unique_number_when_deleted_at_null",
            ),
        ]

    def __str__(self):
        return f"{self.approval_id} v{self.number}"


class ApprovalDecision(ProjectBaseModel):
    """
    The approval of one step on one version. A carried decision was given on an earlier version (``source_version``,
    a version number) and kept through ``carried_from_version`` because the step does not restart.

    ``step`` does not cascade: a step removed from the workflow stays in the snapshots and decisions of older
    versions.
    """

    version = models.ForeignKey(ApprovalVersion, on_delete=models.CASCADE, related_name="decisions")
    step = models.ForeignKey(ApprovalStep, on_delete=models.DO_NOTHING, db_constraint=False, related_name="decisions")
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="approval_decisions"
    )
    decided_at = models.DateTimeField()
    carried = models.BooleanField(default=False)
    source_version = models.PositiveIntegerField()
    carried_from_version = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        verbose_name = "Approval Decision"
        verbose_name_plural = "Approval Decisions"
        db_table = "approval_decisions"
        ordering = ("version", "decided_at")
        constraints = [
            models.UniqueConstraint(
                fields=["version", "step"],
                condition=Q(deleted_at__isnull=True),
                name="approval_decision_unique_step_when_deleted_at_null",
            ),
        ]

    def __str__(self):
        return f"{self.version_id}: {self.step_id}"


class CorrectionRequest(ProjectBaseModel):
    """A request for corrections on a version: its approvals pause until a new version is added."""

    version = models.ForeignKey(ApprovalVersion, on_delete=models.CASCADE, related_name="correction_requests")
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="approval_correction_requests"
    )
    comment = models.TextField(blank=True, default="")

    class Meta:
        verbose_name = "Correction Request"
        verbose_name_plural = "Correction Requests"
        db_table = "approval_correction_requests"
        ordering = ("-created_at",)

    def __str__(self):
        return f"{self.version_id}: {self.requested_by_id}"


class CorrectionAnswerOutcome(models.TextChoices):
    FIXED = "fixed", "Fixed"
    EXPLAINED = "explained", "Explained"


class CorrectionAnswer(ProjectBaseModel):
    """
    The owner's answer to one item of a request for corrections (C8b): the item is the request's own reason
    (``annotation`` empty) or one remark on the version it was made on. The answer is "fixed" or "explained" with a
    short text, and is shown to the approvers next to the next version.
    """

    correction_request = models.ForeignKey(CorrectionRequest, on_delete=models.CASCADE, related_name="answers")
    annotation = models.ForeignKey(
        "db.DocumentAnnotation", on_delete=models.CASCADE, null=True, blank=True, related_name="+"
    )
    outcome = models.CharField(max_length=20, choices=CorrectionAnswerOutcome.choices)
    text = models.TextField(blank=True, default="")
    answered_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")
    answered_at = models.DateTimeField()

    class Meta:
        verbose_name = "Correction Answer"
        verbose_name_plural = "Correction Answers"
        db_table = "approval_correction_answers"
        ordering = ("answered_at",)
        constraints = [
            models.UniqueConstraint(
                fields=["correction_request", "annotation"],
                condition=Q(deleted_at__isnull=True, annotation__isnull=False),
                name="correction_answer_unique_annotation",
            ),
            models.UniqueConstraint(
                fields=["correction_request"],
                condition=Q(deleted_at__isnull=True, annotation__isnull=True),
                name="correction_answer_unique_general",
            ),
        ]

    def __str__(self):
        return f"{self.correction_request_id}: {self.outcome}"


class ApprovalEventVerb(models.TextChoices):
    CREATED = "created", "Created"
    VERSION_ADDED = "version_added", "Version added"
    STEP_APPROVED = "step_approved", "Step approved"
    APPROVED = "approved", "Approved"
    CORRECTIONS_REQUESTED = "corrections_requested", "Corrections requested"
    WORKFLOW_CHANGED = "workflow_changed", "Workflow changed"
    APPROVALS_RESET = "approvals_reset", "Approvals reset"
    DELEGATED = "delegated", "Step delegated"
    CORRECTIONS_ANSWERED = "corrections_answered", "Corrections answered"
    VERSION_WITHDRAWN = "version_withdrawn", "Version withdrawn"
    ESCALATED = "escalated", "Escalated"
    FILE_REMOVED = "file_removed", "File removed"


class ApprovalEvent(ProjectBaseModel):
    """The append-only history of an acceptance. Rows are only ever added."""

    approval = models.ForeignKey(Approval, on_delete=models.CASCADE, related_name="events")
    version = models.ForeignKey(
        ApprovalVersion, on_delete=models.SET_NULL, null=True, blank=True, related_name="events"
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="approval_events"
    )
    verb = models.CharField(max_length=40, choices=ApprovalEventVerb.choices)
    payload = models.JSONField(default=dict)

    class Meta:
        verbose_name = "Approval Event"
        verbose_name_plural = "Approval Events"
        db_table = "approval_events"
        ordering = ("-created_at",)
        indexes = [models.Index(fields=["approval", "created_at"], name="approval_event_approval_idx")]

    def __str__(self):
        return f"{self.approval_id}: {self.verb}"
