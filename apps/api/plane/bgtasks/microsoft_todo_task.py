# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Keeps people's Microsoft To Do in step with their work items (see ``docs/microsoft-todo.md``)."""

import logging

from celery import shared_task

from plane.bgtasks.email_notification_task import acquire_lock, release_lock
from plane.db.models import MicrosoftTodoConnection
from plane.utils.exception_logger import log_exception
from plane.utils.microsoft_todo.client import TodoAuthError, TodoClient, TodoError
from plane.utils.microsoft_todo.connection import get_todo_settings, read_refresh_token, save_refresh_token
from plane.utils.microsoft_todo.sync import TodoSync, connections_to_sync

logger = logging.getLogger("plane.worker")

# Longer than a run takes; a run that dies leaves the lock to expire
LOCK_SECONDS = 15 * 60


def _lock_id(connection_id):
    return f"microsoft-todo-sync-{connection_id}"


@shared_task
def stack_microsoft_todo_syncs():
    """Every few minutes (beat): one sync per connected person, unless the switch is off."""
    if not get_todo_settings().enabled:
        return
    for connection_id in connections_to_sync().values_list("id", flat=True):
        sync_microsoft_todo.delay(str(connection_id))


@shared_task
def sync_microsoft_todo(connection_id):
    settings = get_todo_settings()
    if not settings.enabled:
        return
    if not acquire_lock(_lock_id(connection_id), expire_time=LOCK_SECONDS):
        return  # the previous run for this person is still going
    try:
        connection = connections_to_sync().select_related("user", "user__profile").filter(pk=connection_id).first()
        if connection is None:
            return
        _run(connection, settings)
    finally:
        release_lock(_lock_id(connection_id))


def _run(connection, settings, transport=None):
    client = TodoClient(
        tenant_id=settings.tenant_id,
        client_id=settings.client_id,
        client_secret=settings.client_secret,
        refresh_token=read_refresh_token(connection),
        transport=transport,
    )
    try:
        with client:
            result = TodoSync(connection, client).run()
        logger.info(
            "Microsoft To Do synced: %s created, %s updated, %s removed, %s closed in Pi-Plane, %s unticked, "
            "%s due dates taken over, %s due dates refused, %s work items made from To Do, %s not made",
            result.created,
            result.updated,
            result.removed,
            result.closed_in_plane,
            result.reopened_in_todo,
            result.dates_in_plane,
            result.dates_refused,
            result.made_in_plane,
            result.not_made,
        )
    except TodoAuthError as exc:
        connection.status = MicrosoftTodoConnection.Status.NEEDS_SIGN_IN
        connection.last_error = str(exc)
        connection.save(update_fields=["status", "last_error", "updated_at"], disable_auto_set_user=True)
    except TodoError as exc:
        # Microsoft is down or limiting requests: the next run tries again
        connection.last_error = str(exc)
        connection.save(update_fields=["last_error", "updated_at"], disable_auto_set_user=True)
    except Exception as exc:  # noqa: BLE001 - one person's failure must not stop the others
        log_exception(exc)
        connection.last_error = "The sync failed unexpectedly."
        connection.save(update_fields=["last_error", "updated_at"], disable_auto_set_user=True)
    finally:
        # Even after a failure: the refresh token may have been renewed before it
        save_refresh_token(connection, client.refresh_token)
