# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""A person's connection to Microsoft To Do: made with Connect in their profile settings, used by the sync."""

import logging
import os
from dataclasses import dataclass, field

from plane.db.models import MicrosoftTodoConnection
from plane.license.utils.encryption import decrypt_data, encrypt_data

logger = logging.getLogger("plane.authentication")


ENABLED_KEY = "IS_MICROSOFT_TODO_ENABLED"
TENANT_ID_KEY = "MICROSOFT_TODO_TENANT_ID"
CLIENT_ID_KEY = "MICROSOFT_TODO_CLIENT_ID"
CLIENT_SECRET_KEY = "MICROSOFT_TODO_CLIENT_SECRET"


@dataclass(frozen=True)
class TodoSettings:
    """The Entra app registration people connect their To Do through, and whether connecting is switched on."""

    enabled: bool
    tenant_id: str = ""
    client_id: str = ""
    # Kept out of repr, so that a settings object in a log or a traceback does not show it
    client_secret: str = field(default="", repr=False)

    @property
    def has_credentials(self):
        return bool(self.tenant_id and self.client_id and self.client_secret)

    @property
    def is_usable(self):
        """Switched on and complete: people see the Connect button, and the sync runs."""
        return self.enabled and self.has_credentials


def get_todo_settings():
    """The settings saved in God mode (Integrations → Microsoft To Do); until saved, the environment variables."""
    from plane.license.utils.instance_value import get_configuration_value

    enabled, tenant_id, client_id, client_secret = get_configuration_value(
        [
            {"key": ENABLED_KEY, "default": os.environ.get(ENABLED_KEY, "0")},
            {"key": TENANT_ID_KEY, "default": os.environ.get(TENANT_ID_KEY, "")},
            {"key": CLIENT_ID_KEY, "default": os.environ.get(CLIENT_ID_KEY, "")},
            {"key": CLIENT_SECRET_KEY, "default": os.environ.get(CLIENT_SECRET_KEY, "")},
        ]
    )
    settings = TodoSettings(
        enabled=str(enabled or "").strip() == "1",
        tenant_id=str(tenant_id or "").strip(),
        client_id=str(client_id or "").strip(),
        client_secret=str(client_secret or "").strip(),
    )
    # Callers only ever ask "is it on?": incomplete settings count as off
    return settings if settings.is_usable else TodoSettings(enabled=False)


def configuration_error(data):
    """What is wrong with the To Do values of a configuration about to be saved, or None (as for SharePoint)."""
    from plane.utils.sharepoint.client import validate_client_id, validate_tenant_id
    from plane.utils.sharepoint.errors import SharePointInputError

    for key, validate in ((TENANT_ID_KEY, validate_tenant_id), (CLIENT_ID_KEY, validate_client_id)):
        value = str(data.get(key) or "").strip() if key in data else ""
        if value:
            try:
                validate(value)
            except SharePointInputError as error:
                return error.message
    if ENABLED_KEY in data and str(data.get(ENABLED_KEY) or "").strip() not in ("", "0", "1"):
        return "The Microsoft To Do switch must be 0 or 1."
    return None


def store_connection(user, *, refresh_token, object_id, account_email=""):
    """Keep (or renew) the person's connection with the refresh token Microsoft gave when they connected, encrypted."""
    if not refresh_token or not object_id:
        # No refresh token: offline_access was not granted (the permission is missing or was not consented to)
        logger.warning("Microsoft To Do: connecting brought no refresh token; the person is not connected")
        return None
    encrypted = encrypt_data(refresh_token)
    if not encrypted:
        return None
    connection, created = MicrosoftTodoConnection.all_objects.get_or_create(
        user=user,
        defaults={"object_id": str(object_id), "refresh_token": encrypted, "account_email": account_email[:255]},
    )
    if not created:
        if connection.object_id != str(object_id):
            # Another Microsoft account: what was made in the old one's To Do is not this account's to manage
            connection.lists.all().delete(soft=False)
        connection.object_id = str(object_id)
        connection.account_email = account_email[:255]
        connection.refresh_token = encrypted
        connection.status = MicrosoftTodoConnection.Status.ACTIVE
        connection.last_error = ""
        connection.deleted_at = None
        connection.save(disable_auto_set_user=True)
    return connection


def read_refresh_token(connection):
    return decrypt_data(connection.refresh_token)


def save_refresh_token(connection, refresh_token):
    """Keep the refresh token Microsoft handed out with the last access token, if it changed."""
    if refresh_token and refresh_token != read_refresh_token(connection):
        connection.refresh_token = encrypt_data(refresh_token)
        connection.save(update_fields=["refresh_token", "updated_at"], disable_auto_set_user=True)
