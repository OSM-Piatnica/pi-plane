# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("db", "0175_initiative_target_metric"),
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
                ],
                max_length=40,
            ),
        ),
    ]
