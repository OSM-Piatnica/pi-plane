# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

# C8b of the roadmap (docs/acceptance.md): the owner's answers to the items of a request for corrections, and
# withdrawal of a version sent by mistake.

import uuid

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("db", "0178_approval_step_delegation"),
    ]

    operations = [
        migrations.AddField(
            model_name="approvalversion",
            name="withdrawn_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="approvalversion",
            name="withdrawn_by",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="+",
                to=settings.AUTH_USER_MODEL,
            ),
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
                ],
                max_length=40,
            ),
        ),
        migrations.CreateModel(
            name="CorrectionAnswer",
            fields=[
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="Created At")),
                ("updated_at", models.DateTimeField(auto_now=True, verbose_name="Last Modified At")),
                ("deleted_at", models.DateTimeField(blank=True, null=True, verbose_name="Deleted At")),
                (
                    "id",
                    models.UUIDField(
                        db_index=True,
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                        unique=True,
                    ),
                ),
                (
                    "outcome",
                    models.CharField(choices=[("fixed", "Fixed"), ("explained", "Explained")], max_length=20),
                ),
                ("text", models.TextField(blank=True, default="")),
                ("answered_at", models.DateTimeField()),
                (
                    "annotation",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="+",
                        to="db.documentannotation",
                    ),
                ),
                (
                    "answered_by",
                    models.ForeignKey(
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "correction_request",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="answers",
                        to="db.correctionrequest",
                    ),
                ),
                (
                    "created_by",
                    models.ForeignKey(
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="%(class)s_created_by",
                        to=settings.AUTH_USER_MODEL,
                        verbose_name="Created By",
                    ),
                ),
                (
                    "project",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE, related_name="project_%(class)s", to="db.project"
                    ),
                ),
                (
                    "updated_by",
                    models.ForeignKey(
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="%(class)s_updated_by",
                        to=settings.AUTH_USER_MODEL,
                        verbose_name="Last Modified By",
                    ),
                ),
                (
                    "workspace",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="workspace_%(class)s",
                        to="db.workspace",
                    ),
                ),
            ],
            options={
                "verbose_name": "Correction Answer",
                "verbose_name_plural": "Correction Answers",
                "db_table": "approval_correction_answers",
                "ordering": ("answered_at",),
                "constraints": [
                    models.UniqueConstraint(
                        condition=models.Q(("annotation__isnull", False), ("deleted_at__isnull", True)),
                        fields=("correction_request", "annotation"),
                        name="correction_answer_unique_annotation",
                    ),
                    models.UniqueConstraint(
                        condition=models.Q(("annotation__isnull", True), ("deleted_at__isnull", True)),
                        fields=("correction_request",),
                        name="correction_answer_unique_general",
                    ),
                ],
            },
        ),
    ]
