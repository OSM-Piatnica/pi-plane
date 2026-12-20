# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from django.db import migrations


def clear_workspace_invitation_message(apps, schema_editor):
    """Drop the rendered invitation emails (with their accept links) stored on workspace invitations.

    Responded and soft-deleted invitations are cleared too: nothing reads ``message``.
    """
    apps.get_model("db", "WorkspaceMemberInvite")._base_manager.filter(message__contains="token=").update(message=None)


class Migration(migrations.Migration):
    dependencies = [
        ("db", "0181_project_identifier_length"),
    ]

    operations = [
        migrations.RunPython(clear_workspace_invitation_message, migrations.RunPython.noop),
    ]
