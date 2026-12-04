# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Microsoft To Do → Pi-Plane: the due day last sent for each task, so a due date changed in To Do can be taken
over, and the tasks of a list that were not made into work items."""

from django.db import migrations, models


def fill_sent_due(apps, schema_editor):
    # What the sync sent last is the work item's finish date, else its due date (as build_task does)
    Task = apps.get_model("db", "MicrosoftTodoTask")
    for task in Task.objects.select_related("issue").iterator():
        task.sent_due = task.issue.finish_date or task.issue.target_date
        task.save(update_fields=["sent_due"])


class Migration(migrations.Migration):
    dependencies = [
        ("db", "0174_microsoft_todo"),
    ]

    operations = [
        migrations.AddField(
            model_name="microsofttodotask",
            name="sent_due",
            field=models.DateField(blank=True, null=True),
        ),
        migrations.RunPython(fill_sent_due, migrations.RunPython.noop),
        migrations.AddField(
            model_name="microsofttodolist",
            name="ignored_task_ids",
            field=models.JSONField(blank=True, default=list),
        ),
    ]
