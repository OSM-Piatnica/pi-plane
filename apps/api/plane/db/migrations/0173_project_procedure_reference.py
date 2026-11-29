# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

# Procedure references (A4): the per-project switch, the version and document of the procedure on the project, and a
# key that marks the properties the feature seeds on the default work item type.

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("db", "0169_ukrainian_language_code_uk"),
    ]

    operations = [
        migrations.AddField(
            model_name="project",
            name="is_procedure_reference_enabled",
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name="project",
            name="procedure_version",
            field=models.CharField(blank=True, max_length=64, null=True),
        ),
        migrations.AddField(
            model_name="project",
            name="procedure_url",
            field=models.URLField(blank=True, max_length=2048, null=True),
        ),
        migrations.AddField(
            model_name="issuetypeproperty",
            name="key",
            field=models.CharField(blank=True, max_length=64, null=True),
        ),
        migrations.AddConstraint(
            model_name="issuetypeproperty",
            constraint=models.UniqueConstraint(
                condition=models.Q(("deleted_at__isnull", True), ("key__isnull", False)),
                fields=("issue_type", "key"),
                name="issue_type_property_unique_key_per_type_not_deleted",
            ),
        ),
    ]
