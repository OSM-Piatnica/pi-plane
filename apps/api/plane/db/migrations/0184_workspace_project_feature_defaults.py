# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("db", "0183_approval_version_file_removal"),
    ]

    operations = [
        migrations.AddField(
            model_name="workspace",
            name="project_feature_defaults",
            field=models.JSONField(blank=True, default=dict),
        ),
    ]
