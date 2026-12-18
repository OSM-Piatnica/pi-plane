# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

# Project identifiers of up to 16 characters (were 12): widens the two columns that hold one.

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("db", "0180_approval_step_escalation"),
    ]

    operations = [
        migrations.AlterField(
            model_name="project",
            name="identifier",
            field=models.CharField(db_index=True, max_length=16, verbose_name="Project Identifier"),
        ),
        migrations.AlterField(
            model_name="projectidentifier",
            name="name",
            field=models.CharField(db_index=True, max_length=16),
        ),
    ]
