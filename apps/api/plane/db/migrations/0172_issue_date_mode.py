# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

# Date modes and external wait of work items (D7 of the roadmap, SPEC-03). Every existing work item gets the mode
# `both`, the behaviour it had before.

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("db", "0169_ukrainian_language_code_uk"),
    ]

    operations = [
        migrations.AddField(
            model_name="issue",
            name="date_mode",
            field=models.CharField(
                choices=[
                    ("both", "Start and finish known"),
                    ("start_known", "Start known, finish estimated"),
                    ("deadline_known", "Due date known, start estimated"),
                ],
                default="both",
                max_length=16,
            ),
        ),
        migrations.AddField(
            model_name="issue",
            name="is_external_wait",
            field=models.BooleanField(default=False),
        ),
    ]
