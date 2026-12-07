# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

# Escalation of an approval step after its due date (C8c): the history event ``escalated``. Only the choices of the
# verb change; nothing is stored in a new column (the event itself says which step, version and due date it escalated).

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("db", "0179_approval_rejection_reasons"),
    ]

    operations = [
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
                ],
                max_length=40,
            ),
        ),
    ]
