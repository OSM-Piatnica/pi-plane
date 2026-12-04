# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""What Pi-Plane keeps to mirror a person's work items in their Microsoft To Do (see ``docs/microsoft-todo.md``)."""

from django.conf import settings
from django.db import models

from .base import BaseModel


class MicrosoftTodoConnection(BaseModel):
    """A person's link to their Microsoft To Do: the refresh token Entra gave when they connected, encrypted."""

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        # Microsoft no longer accepts the token (password reset, consent withdrawn, expired): connecting again fixes it
        NEEDS_SIGN_IN = "needs_sign_in", "Needs sign-in"

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="microsoft_todo")
    # The Entra object id (oid) of the account the token belongs to, and its address (shown in the profile settings)
    object_id = models.CharField(max_length=64)
    account_email = models.CharField(max_length=255, blank=True, default="")
    # Encrypted with plane.license.utils.encryption; never written to a log or an answer
    refresh_token = models.TextField(blank=True, default="")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)
    # A short, fixed description of the last failure (never a message of Microsoft or an exception)
    last_error = models.CharField(max_length=255, blank=True, default="")
    last_synced_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Microsoft To Do connection"
        verbose_name_plural = "Microsoft To Do connections"
        db_table = "microsoft_todo_connections"
        ordering = ("-created_at",)

    def __str__(self):
        return f"{self.user_id} ({self.status})"


class MicrosoftTodoList(BaseModel):
    """The To Do list Pi-Plane made for one project in one person's To Do."""

    connection = models.ForeignKey(MicrosoftTodoConnection, on_delete=models.CASCADE, related_name="lists")
    project = models.ForeignKey("db.Project", on_delete=models.CASCADE, related_name="microsoft_todo_lists")
    list_id = models.CharField(max_length=255)
    display_name = models.CharField(max_length=255)
    # Tasks the person added to this list in To Do that Pi-Plane did not make into work items (a guest, a rule
    # refused it, ticked off already): left alone, and not tried again on every run
    ignored_task_ids = models.JSONField(default=list, blank=True)

    class Meta:
        verbose_name = "Microsoft To Do list"
        verbose_name_plural = "Microsoft To Do lists"
        db_table = "microsoft_todo_lists"
        ordering = ("-created_at",)
        constraints = [
            models.UniqueConstraint(fields=["connection", "project"], name="microsoft_todo_list_unique_project"),
        ]

    def __str__(self):
        return self.display_name


class MicrosoftTodoTask(BaseModel):
    """One work item as a task in one person's To Do, and what was last sent for it."""

    connection = models.ForeignKey(MicrosoftTodoConnection, on_delete=models.CASCADE, related_name="tasks")
    todo_list = models.ForeignKey(MicrosoftTodoList, on_delete=models.CASCADE, related_name="tasks")
    issue = models.ForeignKey("db.Issue", on_delete=models.CASCADE, related_name="microsoft_todo_tasks")
    task_id = models.CharField(max_length=255)
    # A hash of what was last sent: the task is only sent again when it changes in Pi-Plane
    fingerprint = models.CharField(max_length=64)
    # Whether the task was last sent as completed
    sent_completed = models.BooleanField(default=False)
    # The person ticked the task off in To Do and Pi-Plane has acted on it (so it does not act twice)
    completion_handled = models.BooleanField(default=False)
    # The due day last sent (None: sent without one). A different day in To Do means the person changed it there
    sent_due = models.DateField(null=True, blank=True)

    class Meta:
        verbose_name = "Microsoft To Do task"
        verbose_name_plural = "Microsoft To Do tasks"
        db_table = "microsoft_todo_tasks"
        ordering = ("-created_at",)
        constraints = [
            models.UniqueConstraint(fields=["connection", "issue"], name="microsoft_todo_task_unique_issue"),
        ]

    def __str__(self):
        return f"{self.issue_id} -> {self.task_id}"
