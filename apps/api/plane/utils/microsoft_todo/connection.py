# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""A person's connection to Microsoft To Do: made at sign-in with Microsoft, used by the sync."""

import logging
from dataclasses import dataclass, field

from plane.db.models import MicrosoftTodoConnection
from plane.license.utils.encryption import decrypt_data, encrypt_data

logger = logging.getLogger("plane.authentication")


@dataclass(frozen=True)
class TodoSettings:
    """The Entra app the refresh tokens belong to, and whether the To Do sync is switched on."""

    enabled: bool
    tenant_id: str = ""
    client_id: str = ""
    client_secret: str = field(default="", repr=False)


def get_todo_settings():
    """On when the Microsoft sign-in is switched on and fully set up and its Microsoft To Do switch is on."""
    from plane.authentication.provider.oidc.registry import enabled_oidc_providers, get_provider_spec

    spec = get_provider_spec("entra")
    if spec is None or not any(provider["key"] == spec.key for provider in enabled_oidc_providers()):
        return TodoSettings(enabled=False)
    config = spec.load_config()
    if not spec.syncs_todo(config):
        return TodoSettings(enabled=False)
    return TodoSettings(
        enabled=True,
        tenant_id=spec._tenant(config),
        client_id=str(config.get("CLIENT_ID") or "").strip(),
        client_secret=str(config.get("CLIENT_SECRET") or "").strip(),
    )


def store_connection(user, *, refresh_token, object_id):
    """Keep (or renew) the person's connection with the refresh token of their sign-in, encrypted."""
    if not refresh_token or not object_id:
        # No refresh token: offline_access was not granted (the permission is missing or was not consented to)
        logger.warning("Microsoft To Do: a sign-in brought no refresh token; the person is not connected")
        return None
    encrypted = encrypt_data(refresh_token)
    if not encrypted:
        return None
    connection, created = MicrosoftTodoConnection.all_objects.get_or_create(
        user=user,
        defaults={"object_id": str(object_id), "refresh_token": encrypted},
    )
    if not created:
        if connection.object_id != str(object_id):
            # Another Microsoft account: what was made in the old one's To Do is not this account's to manage
            connection.lists.all().delete(soft=False)
        connection.object_id = str(object_id)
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
