# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The person's Microsoft To Do connection, for Profile settings → Connections (see docs/microsoft-todo.md)."""

from rest_framework import status
from rest_framework.response import Response

from plane.app.views.base import BaseAPIView
from plane.db.models import MicrosoftTodoConnection
from plane.utils.microsoft_todo.connection import get_todo_settings


class MicrosoftTodoConnectionEndpoint(BaseAPIView):
    def get(self, request):
        connection = MicrosoftTodoConnection.objects.filter(user=request.user).first()
        return Response(
            {
                # Whether the administrator switched it on in God mode (otherwise the card is not shown)
                "available": get_todo_settings().enabled,
                "connected": connection is not None,
                # "active", or "needs_sign_in" when Microsoft no longer accepts the connection
                "status": connection.status if connection else None,
                "account_email": connection.account_email if connection else None,
                "last_synced_at": connection.last_synced_at if connection else None,
            }
        )

    def delete(self, request):
        """Stops the sync; what is already in the person's To Do stays there."""
        MicrosoftTodoConnection.all_objects.filter(user=request.user).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
