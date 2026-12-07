# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

# Django imports
from django.db import models

# Module imports
from .base import BaseModel


class WorkspaceRoleDefaultApp(BaseModel):
    """The app people of one workspace role land in when they have not chosen a default app themselves.

    One row per workspace and role (20 admin, 15 member, 5 guest); ``app`` is a key of
    ``plane.utils.app_rail.APP_RAIL_APP_KEYS``, or null for "no default for this role". It is a table of its own
    and not a field of ``Workspace`` or ``WorkspaceMember``, so the fork adds nothing to models upstream edits.
    See ``docs/app-rail.md``.
    """

    workspace = models.ForeignKey("db.Workspace", on_delete=models.CASCADE, related_name="role_default_apps")
    role = models.PositiveSmallIntegerField()
    app = models.CharField(max_length=50, null=True, blank=True)

    class Meta:
        unique_together = ["workspace", "role", "deleted_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["workspace", "role"],
                condition=models.Q(deleted_at__isnull=True),
                name="workspace_role_default_app_unique_workspace_role_when_deleted_at_null",
            )
        ]
        verbose_name = "Workspace Role Default App"
        verbose_name_plural = "Workspace Role Default Apps"
        db_table = "workspace_role_default_apps"
        ordering = ("-created_at",)

    def __str__(self):
        return f"{self.workspace.name} {self.role} {self.app}"
