# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

# Removing the file of a version of an acceptance (C8d): the document version is marked purged, the approval version
# keeps who removed the file, when and why, and the history has a ``file_removed`` event.

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("db", "0182_clear_workspace_invitation_message"),
    ]

    operations = [
        migrations.AddField(
            model_name="documentversion",
            name="purged_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="approvalversion",
            name="file_removed_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="approvalversion",
            name="file_removed_by",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="+",
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.AddField(
            model_name="approvalversion",
            name="file_removal_reason",
            field=models.TextField(blank=True, default=""),
        ),
        migrations.AlterField(
            model_name="approvalevent",
            name="verb",
            field=models.CharField(
                choices=[
                    ("created", "Created"),
                    ("version_added", "Version added"),
                    ("step_approved", "Step approved"),
                    ("approved", "Approved"),
                    ("corrections_requested", "Corrections requested"),
                    ("workflow_changed", "Workflow changed"),
                    ("approvals_reset", "Approvals reset"),
                    ("delegated", "Step delegated"),
                    ("corrections_answered", "Corrections answered"),
                    ("version_withdrawn", "Version withdrawn"),
                    ("escalated", "Escalated"),
                    ("file_removed", "File removed"),
                ],
                max_length=40,
            ),
        ),
    ]
