# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# Modified by Okręgowa Spółdzielnia Mleczarska w Piątnicy in 2026.
# See the LICENSE file for details.

# Python imports
import pytz
from uuid import uuid4
from enum import Enum

# Django imports
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models, transaction
from django.db.models import Q

# Module imports
from plane.db.mixins import AuditModel, ChangeTrackerMixin

from .base import BaseModel
from .workspace import MONDAY, START_OF_THE_WEEK_CHOICES
from plane.utils.weekend_days import default_weekend_days, validate_weekend_days

# Longest project identifier (the "PROJ" in PROJ-12); the web constant PROJECT_IDENTIFIER_MAX_LENGTH in
# packages/constants/src/project.ts must match.
PROJECT_IDENTIFIER_MAX_LENGTH = 16

ROLE_CHOICES = ((20, "Admin"), (15, "Member"), (5, "Guest"))


class ROLE(Enum):
    ADMIN = 20
    MEMBER = 15
    GUEST = 5


class ProjectNetwork(Enum):
    """Who can see a project and how someone gets in.

    SECRET: invisible to everyone who is not a member (workspace admins still list it); members join by invitation.
    PRIVATE: listed for workspace members, but its content is locked: people request access or are invited.
    PUBLIC: listed for workspace members, who can join it at once.
    """

    SECRET = 0
    PRIVATE = 1
    PUBLIC = 2

    @classmethod
    def choices(cls):
        return [(0, "Secret"), (1, "Private"), (2, "Public")]


def get_default_props():
    return {
        "filters": {
            "priority": None,
            "state": None,
            "state_group": None,
            "assignees": None,
            "created_by": None,
            "labels": None,
            "start_date": None,
            "target_date": None,
            "subscriber": None,
        },
        "display_filters": {
            "group_by": None,
            "order_by": "created_at",
            "type": None,
            "sub_issue": False,
            "show_empty_groups": True,
            "layout": "list",
            "calendar_date_range": "",
        },
    }


def get_default_preferences():
    return {"pages": {"block_display": True}, "navigation": {"default_tab": "work_items", "hide_in_more_menu": []}}


class Project(ChangeTrackerMixin, BaseModel):
    TRACKED_FIELDS = ["timezone", "weekend_days"]

    NETWORK_CHOICES = ((0, "Secret"), (1, "Private"), (2, "Public"))
    name = models.CharField(max_length=255, verbose_name="Project Name")
    description = models.TextField(verbose_name="Project Description", blank=True)
    description_text = models.JSONField(verbose_name="Project Description RT", blank=True, null=True)
    description_html = models.JSONField(verbose_name="Project Description HTML", blank=True, null=True)
    network = models.PositiveSmallIntegerField(default=2, choices=NETWORK_CHOICES)
    workspace = models.ForeignKey("db.WorkSpace", on_delete=models.CASCADE, related_name="workspace_project")
    identifier = models.CharField(
        max_length=PROJECT_IDENTIFIER_MAX_LENGTH, verbose_name="Project Identifier", db_index=True
    )
    default_assignee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="default_assignee",
        null=True,
        blank=True,
    )
    project_lead = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="project_lead",
        null=True,
        blank=True,
    )
    emoji = models.CharField(max_length=255, null=True, blank=True)
    icon_prop = models.JSONField(null=True)
    module_view = models.BooleanField(default=False)
    cycle_view = models.BooleanField(default=False)
    issue_views_view = models.BooleanField(default=False)
    page_view = models.BooleanField(default=True)
    intake_view = models.BooleanField(default=False)
    is_time_tracking_enabled = models.BooleanField(default=False)
    is_issue_type_enabled = models.BooleanField(default=False)
    is_workflow_enabled = models.BooleanField(default=False)
    is_parent_completion_rule_enabled = models.BooleanField(default=False)
    is_blocked_status_rule_enabled = models.BooleanField(default=False)
    is_assignee_edit_rule_enabled = models.BooleanField(default=False)
    # Relation types people may add; blocked_by and blocking are always available (plane.utils.relation_type_toggles)
    is_relation_schedule_enabled = models.BooleanField(default=False)
    is_relation_traceability_enabled = models.BooleanField(default=False)
    is_relation_relates_to_enabled = models.BooleanField(default=True)
    is_relation_duplicate_enabled = models.BooleanField(default=True)
    # Offer to move dependent work items when a date change breaks a relation; off refuses the change
    # (plane.utils.issue_reschedule)
    is_reschedule_offer_enabled = models.BooleanField(default=True)
    # Roles of departments on work items (plane.utils.raci)
    is_raci_enabled = models.BooleanField(default=False)
    # Procedure references: the "Procedure step" and "Form" properties of the default type, and the version and
    # document of the procedure the project follows (plane.utils.procedure_references)
    is_procedure_reference_enabled = models.BooleanField(default=False)
    procedure_version = models.CharField(max_length=64, null=True, blank=True)
    procedure_url = models.URLField(max_length=2048, null=True, blank=True)
    guest_view_all_features = models.BooleanField(default=False)
    cover_image = models.TextField(blank=True, null=True)
    cover_image_asset = models.ForeignKey(
        "db.FileAsset",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="project_cover_image",
    )
    estimate = models.ForeignKey("db.Estimate", on_delete=models.SET_NULL, related_name="projects", null=True)
    archive_in = models.IntegerField(default=0, validators=[MinValueValidator(0), MaxValueValidator(12)])
    close_in = models.IntegerField(default=0, validators=[MinValueValidator(0), MaxValueValidator(12)])
    logo_props = models.JSONField(default=dict)
    default_state = models.ForeignKey("db.State", on_delete=models.SET_NULL, null=True, related_name="default_state")
    archived_at = models.DateTimeField(null=True)
    # timezone
    TIMEZONE_CHOICES = tuple(zip(pytz.common_timezones, pytz.common_timezones))
    timezone = models.CharField(max_length=255, default="UTC", choices=TIMEZONE_CHOICES)
    # First day of the week in this project (0 = Sunday ... 6 = Saturday); copied from the workspace on creation.
    # A person's own preference, when they have one, wins over it.
    start_of_the_week = models.PositiveSmallIntegerField(choices=START_OF_THE_WEEK_CHOICES, default=MONDAY)
    # Days that count as non-working time in this project (0 = Sunday ... 6 = Saturday); copied from the workspace on
    # creation. Calendars and the timeline shade them, and durations counted in days skip them.
    weekend_days = models.JSONField(default=default_weekend_days, validators=[validate_weekend_days])
    start_date = models.DateField(null=True, blank=True)
    target_date = models.DateField(null=True, blank=True)
    # external_id for imports
    external_source = models.CharField(max_length=255, null=True, blank=True)
    external_id = models.CharField(max_length=255, blank=True, null=True)

    def __init__(self, *args, **kwargs):
        # Track if timezone is provided, if so, don't override it with the workspace timezone when saving
        self.is_timezone_provided = kwargs.get("timezone") is not None
        # Same for the first day of the week
        self.is_start_of_the_week_provided = kwargs.get("start_of_the_week") is not None
        # ... and for the weekend days
        self.is_weekend_days_provided = kwargs.get("weekend_days") is not None
        super().__init__(*args, **kwargs)

    @property
    def cover_image_url(self):
        # Return cover image url
        if self.cover_image_asset:
            return self.cover_image_asset.asset_url

        # Return cover image url
        if self.cover_image:
            return self.cover_image

        return None

    def __str__(self):
        """Return name of the project"""
        return f"{self.name} <{self.workspace.name}>"

    FORBIDDEN_IDENTIFIER_CHARS_PATTERN = r"^.*[&+,:;$^}{*=?@#|'<>.()%!-].*$"
    # Project names may contain "+", "-", "&", ",", ".", parentheses, "@", "#", "!", "?" and ":" (unlike identifiers)
    FORBIDDEN_NAME_CHARS_PATTERN = r"^.*[;$^}{*=|'<>%].*$"
    # Human-readable list of the characters blocked by FORBIDDEN_NAME_CHARS_PATTERN, used in error messages
    FORBIDDEN_NAME_CHARS_DISPLAY = "; $ ^ { } * = | ' < > %"

    class Meta:
        unique_together = [
            ["identifier", "workspace", "deleted_at"],
            ["name", "workspace", "deleted_at"],
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["identifier", "workspace"],
                condition=Q(deleted_at__isnull=True),
                name="project_unique_identifier_workspace_when_deleted_at_null",
            ),
            models.UniqueConstraint(
                fields=["name", "workspace"],
                condition=Q(deleted_at__isnull=True),
                name="project_unique_name_workspace_when_deleted_at_null",
            ),
        ]
        verbose_name = "Project"
        verbose_name_plural = "Projects"
        db_table = "projects"
        ordering = ("-created_at",)

    def _retime_intake_snoozes(self, old_timezone):
        """Move open intake snoozes to the same day's midnight in the new timezone.

        A snooze is stored as its day's midnight in the project timezone (see
        IntakeIssue.save()), so a timezone change would otherwise wake it at the
        old zone's midnight.
        """
        # Inline imports: intake.py imports from this module (ProjectBaseModel), and
        # timezone_converter imports plane.db.models.
        from plane.db.models.intake import IntakeIssue, IntakeIssueStatus
        from plane.utils.timezone_converter import project_day_start

        old_tz, new_tz = pytz.timezone(old_timezone), pytz.timezone(self.timezone)
        retimed = []
        # Row locks make a concurrent unsnooze wait, then re-check its filter against the retimed value.
        for intake_issue in (
            IntakeIssue.objects.select_for_update()
            .filter(project_id=self.id, status=IntakeIssueStatus.SNOOZED, snoozed_till__isnull=False)
            .only("id", "snoozed_till")
        ):
            intake_issue.snoozed_till = project_day_start(intake_issue.snoozed_till.astimezone(old_tz).date(), new_tz)
            retimed.append(intake_issue)
        IntakeIssue.objects.bulk_update(retimed, ["snoozed_till"])

    def save(self, *args, **kwargs):
        from plane.db.models import Workspace

        self.identifier = self.identifier.strip().upper()
        is_creating = self._state.adding

        if is_creating and not (
            self.is_timezone_provided and self.is_start_of_the_week_provided and self.is_weekend_days_provided
        ):
            workspace = Workspace.objects.get(id=self.workspace_id)
            if not self.is_timezone_provided:
                self.timezone = workspace.timezone
            if not self.is_start_of_the_week_provided:
                self.start_of_the_week = workspace.start_of_the_week
            if not self.is_weekend_days_provided:
                self.weekend_days = list(workspace.weekend_days)

        # Read before super().save(): the change tracker resets once it returns.
        update_fields = kwargs.get("update_fields")
        if update_fields is not None:
            # Materialize so the membership check below can't exhaust a generator before Django reads it.
            update_fields = kwargs["update_fields"] = tuple(update_fields)
        # A still-deferred timezone is not written, even when update_fields is None.
        timezone_persisted = "timezone" not in self.get_deferred_fields() and (
            update_fields is None or "timezone" in update_fields
        )
        weekend_days_changed = (
            not is_creating
            and "weekend_days" not in self.get_deferred_fields()
            and (update_fields is None or "weekend_days" in update_fields)
            and "weekend_days" in self.old_values
            and sorted(self.old_values["weekend_days"] or []) != sorted(self.weekend_days or [])
        )
        old_timezone = None
        if not is_creating and timezone_persisted:
            # A timezone deferred at load has no tracked original, so compare against the stored one.
            old_timezone = (
                self.old_values["timezone"]
                if "timezone" in self.old_values
                else Project.objects.values_list("timezone", flat=True).get(pk=self.pk)
            )

        if old_timezone is None or old_timezone == self.timezone:
            super().save(*args, **kwargs)
        else:
            # One transaction so the unsnooze beat task never sees the new timezone with old-timezone snoozes.
            with transaction.atomic():
                super().save(*args, **kwargs)
                self._retime_intake_snoozes(old_timezone)

        if weekend_days_changed:
            self._schedule_duration_recompute()

    def _schedule_duration_recompute(self):
        """Durations count working days, so they follow the weekend days: recalculate them once this is committed."""
        # Imported here: the task module imports the models
        from plane.bgtasks.project_duration_task import recompute_project_durations

        project_id = str(self.pk)
        transaction.on_commit(lambda: recompute_project_durations.delay(project_id))


class ProjectBaseModel(BaseModel):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="project_%(class)s")
    workspace = models.ForeignKey("db.Workspace", on_delete=models.CASCADE, related_name="workspace_%(class)s")

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        self.workspace = self.project.workspace
        super(ProjectBaseModel, self).save(*args, **kwargs)


class ProjectMemberInvite(ProjectBaseModel):
    email = models.CharField(max_length=255)
    accepted = models.BooleanField(default=False)
    token = models.CharField(max_length=255)
    message = models.TextField(null=True)
    responded_at = models.DateTimeField(null=True)
    role = models.PositiveSmallIntegerField(choices=ROLE_CHOICES, default=5)

    class Meta:
        verbose_name = "Project Member Invite"
        verbose_name_plural = "Project Member Invites"
        db_table = "project_member_invites"
        ordering = ("-created_at",)

    def __str__(self):
        return f"{self.project.name} {self.email} {self.accepted}"


class ProjectAccessRequest(ProjectBaseModel):
    """A workspace member asking to join a Private project; a project admin approves or rejects it."""

    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    STATUS_CHOICES = ((PENDING, "Pending"), (APPROVED, "Approved"), (REJECTED, "Rejected"))

    requester = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="project_access_requests"
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=PENDING)
    message = models.TextField(blank=True, default="")
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="decided_project_access_requests",
    )
    decided_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            # a person has at most one open request per project; a rejected one can be followed by a new request
            models.UniqueConstraint(
                fields=["project", "requester"],
                condition=Q(status="pending", deleted_at__isnull=True),
                name="project_access_request_unique_pending_per_requester",
            )
        ]
        verbose_name = "Project Access Request"
        verbose_name_plural = "Project Access Requests"
        db_table = "project_access_requests"
        ordering = ("-created_at",)

    def __str__(self):
        return f"{self.requester_id} -> {self.project_id} ({self.status})"


class ProjectMember(ProjectBaseModel):
    member = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="member_project",
    )
    comment = models.TextField(blank=True, null=True)
    role = models.PositiveSmallIntegerField(choices=ROLE_CHOICES, default=5)
    view_props = models.JSONField(default=get_default_props)
    default_props = models.JSONField(default=get_default_props)
    preferences = models.JSONField(default=get_default_preferences)
    sort_order = models.FloatField(default=65535)
    is_active = models.BooleanField(default=True)
    # `role` and `is_active` are always the effective values, whatever gives them. The three fields below say how
    # user groups take part (see plane.utils.project_groups): True when the person belongs to the project only
    # through groups, the best role the groups of the project give them, and the person's own role while a group
    # raised it above that.
    via_group = models.BooleanField(default=False)
    group_role = models.PositiveSmallIntegerField(null=True, blank=True)
    direct_role = models.PositiveSmallIntegerField(null=True, blank=True)

    def save(self, *args, **kwargs):
        if self._state.adding and self.member:
            # Get the minimum sort_order for this member in the workspace
            min_sort_order_result = ProjectUserProperty.objects.filter(
                workspace_id=self.project.workspace_id, user=self.member
            ).aggregate(min_sort_order=models.Min("sort_order"))
            min_sort_order = min_sort_order_result.get("min_sort_order")

            # create project user property with project sort order
            ProjectUserProperty.objects.create(
                workspace_id=self.project.workspace_id,
                project=self.project,
                user=self.member,
                sort_order=(min_sort_order - 10000 if min_sort_order is not None else 65535),
            )

        super(ProjectMember, self).save(*args, **kwargs)

    class Meta:
        unique_together = ["project", "member", "deleted_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["project", "member"],
                condition=Q(deleted_at__isnull=True),
                name="project_member_unique_project_member_when_deleted_at_null",
            )
        ]
        verbose_name = "Project Member"
        verbose_name_plural = "Project Members"
        db_table = "project_members"
        ordering = ("-created_at",)

    def __str__(self):
        """Return members of the project"""
        return f"{self.member.email} <{self.project.name}>"


# TODO: Remove workspace relation later
class ProjectIdentifier(AuditModel):
    workspace = models.ForeignKey("db.Workspace", models.CASCADE, related_name="project_identifiers", null=True)
    project = models.OneToOneField(Project, on_delete=models.CASCADE, related_name="project_identifier")
    name = models.CharField(max_length=PROJECT_IDENTIFIER_MAX_LENGTH, db_index=True)

    class Meta:
        unique_together = ["name", "workspace", "deleted_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["name", "workspace"],
                condition=Q(deleted_at__isnull=True),
                name="unique_name_workspace_when_deleted_at_null",
            )
        ]
        verbose_name = "Project Identifier"
        verbose_name_plural = "Project Identifiers"
        db_table = "project_identifiers"
        ordering = ("-created_at",)


def get_anchor():
    return uuid4().hex


def get_default_views():
    return {
        "list": True,
        "kanban": True,
        "calendar": True,
        "gantt": True,
        "spreadsheet": True,
    }


# DEPRECATED TODO:
# used to get the old anchors for the project deploy boards
class ProjectDeployBoard(ProjectBaseModel):
    anchor = models.CharField(max_length=255, default=get_anchor, unique=True, db_index=True)
    comments = models.BooleanField(default=False)
    reactions = models.BooleanField(default=False)
    intake = models.ForeignKey("db.Intake", related_name="board_intake", on_delete=models.SET_NULL, null=True)
    votes = models.BooleanField(default=False)
    views = models.JSONField(default=get_default_views)

    class Meta:
        unique_together = ["project", "anchor"]
        verbose_name = "Project Deploy Board"
        verbose_name_plural = "Project Deploy Boards"
        db_table = "project_deploy_boards"
        ordering = ("-created_at",)

    def __str__(self):
        """Return project and anchor"""
        return f"{self.anchor} <{self.project.name}>"


class ProjectPublicMember(ProjectBaseModel):
    member = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="public_project_members",
    )

    class Meta:
        unique_together = ["project", "member", "deleted_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["project", "member"],
                condition=models.Q(deleted_at__isnull=True),
                name="project_public_member_unique_project_member_when_deleted_at_null",
            )
        ]
        verbose_name = "Project Public Member"
        verbose_name_plural = "Project Public Members"
        db_table = "project_public_members"
        ordering = ("-created_at",)


class ProjectUserProperty(ProjectBaseModel):
    from .issue import get_default_filters, get_default_display_filters, get_default_display_properties

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="project_property_user",
    )
    filters = models.JSONField(default=get_default_filters)
    display_filters = models.JSONField(default=get_default_display_filters)
    display_properties = models.JSONField(default=get_default_display_properties)
    rich_filters = models.JSONField(default=dict)
    preferences = models.JSONField(default=get_default_preferences)
    sort_order = models.FloatField(default=65535)

    class Meta:
        verbose_name = "Project User Property"
        verbose_name_plural = "Project User Properties"
        db_table = "project_user_properties"
        ordering = ("-created_at",)
        unique_together = ["user", "project", "deleted_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "project"],
                condition=Q(deleted_at__isnull=True),
                name="project_user_property_unique_user_project_when_deleted_at_null",
            )
        ]

    def __str__(self):
        """Return properties status of the project"""
        return str(self.user)
