# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

# Ukrainian is coded `uk` (ISO 639-1) instead of `ua` (the country code, as upstream Plane has it): the saved language
# of profiles and of pending workspace invites moves to the new code.

from django.db import migrations

# Models with a `language` field that holds a code of the interface
_MODELS = ("Profile", "WorkspaceMemberInvite")


def _recode(apps, old, new):
    for model_name in _MODELS:
        model = apps.get_model("db", model_name)
        # the historical model's plain manager, so soft-deleted invites are recoded too
        model.objects.filter(language=old).update(language=new)


def forwards(apps, schema_editor):
    _recode(apps, "ua", "uk")


def backwards(apps, schema_editor):
    _recode(apps, "uk", "ua")


class Migration(migrations.Migration):
    dependencies = [
        ("db", "0168_issue_type_description_template"),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]
