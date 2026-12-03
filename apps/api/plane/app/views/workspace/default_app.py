# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

# Third party imports
from rest_framework import status
from rest_framework.response import Response

# Module imports
from plane.app.permissions import ROLE, allow_permission
from plane.db.models import Workspace, WorkspaceMember
from plane.utils.workspace_default_apps import (
    DEFAULT_APP_ROLES,
    role_default_app_error,
    role_default_app_options,
    role_defaults,
    set_role_default_app,
)
from plane.utils.workspace_features import enabled_workspace_feature_keys

from ..base import BaseAPIView


def _role_name(role):
    return next((name for name, value in DEFAULT_APP_ROLES.items() if value == role), None)


class WorkspaceDefaultAppEndpoint(BaseAPIView):
    """The default app of each workspace role (roadmap E4).

    Every member reads what applies to them: ``role`` (their workspace role by name) and ``default_app`` (the app of
    their role, null when there is none or it cannot be used any more). Workspace admins also get ``role_defaults``
    (every role) and ``options`` (the apps each role may be given now), and are the only ones who change them.
    """

    def _payload(self, workspace, member_role):
        enabled_features = enabled_workspace_feature_keys(workspace)
        defaults = role_defaults(workspace, enabled_features)
        role_name = _role_name(member_role)
        payload = {"role": role_name, "default_app": defaults.get(role_name)}
        if member_role == ROLE.ADMIN.value:
            payload["role_defaults"] = defaults
            payload["options"] = role_default_app_options(enabled_features)
        return payload

    def _member_role(self, request, workspace):
        return WorkspaceMember.objects.get(workspace=workspace, member=request.user, is_active=True).role

    @allow_permission([ROLE.ADMIN, ROLE.MEMBER, ROLE.GUEST], level="WORKSPACE")
    def get(self, request, slug):
        workspace = Workspace.objects.get(slug=slug)
        return Response(self._payload(workspace, self._member_role(request, workspace)), status=status.HTTP_200_OK)

    @allow_permission([ROLE.ADMIN], level="WORKSPACE")
    def patch(self, request, slug):
        workspace = Workspace.objects.get(slug=slug)

        data = request.data
        if not isinstance(data, dict) or not data:
            return Response(
                {"error": "Send an object of role names (admin, member, guest) and an app key or null"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # validate everything first: nothing is saved when one entry is wrong
        enabled_features = enabled_workspace_feature_keys(workspace)
        errors = {}
        for name, app in data.items():
            if name not in DEFAULT_APP_ROLES:
                errors[name] = "Unknown role"
                continue
            error = role_default_app_error(app, DEFAULT_APP_ROLES[name], enabled_features)
            if error:
                errors[name] = error
        if errors:
            return Response(errors, status=status.HTTP_400_BAD_REQUEST)

        for name, app in data.items():
            set_role_default_app(workspace, DEFAULT_APP_ROLES[name], app)

        return Response(self._payload(workspace, self._member_role(request, workspace)), status=status.HTTP_200_OK)
