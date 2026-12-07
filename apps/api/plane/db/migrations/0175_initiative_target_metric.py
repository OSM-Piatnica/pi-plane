# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

# Target metric of goals and initiatives (F5): a name, a unit, the start, the target and the current value, and the
# value a status update carried.

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("db", "0174_workspace_default_app_per_role"),
    ]

    operations = [
        migrations.AddField(
            model_name="initiative",
            name="metric_name",
            field=models.CharField(blank=True, default="", max_length=255),
        ),
        migrations.AddField(
            model_name="initiative",
            name="metric_unit",
            field=models.CharField(blank=True, default="", max_length=32),
        ),
        migrations.AddField(
            model_name="initiative",
            name="metric_start",
            field=models.DecimalField(blank=True, decimal_places=6, max_digits=20, null=True),
        ),
        migrations.AddField(
            model_name="initiative",
            name="metric_target",
            field=models.DecimalField(blank=True, decimal_places=6, max_digits=20, null=True),
        ),
        migrations.AddField(
            model_name="initiative",
            name="metric_current",
            field=models.DecimalField(blank=True, decimal_places=6, max_digits=20, null=True),
        ),
        migrations.AddField(
            model_name="initiativeupdate",
            name="metric_value",
            field=models.DecimalField(blank=True, decimal_places=6, max_digits=20, null=True),
        ),
    ]
