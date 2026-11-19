# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# Modified by Okręgowa Spółdzielnia Mleczarska w Piątnicy in 2026.
# See the LICENSE file for details.

# Python imports
import re

# Django imports
from django.utils import timezone
from django.db.models import Q

# Third party imports
from rest_framework import authentication
from rest_framework.exceptions import AuthenticationFailed, PermissionDenied
from rest_framework.permissions import SAFE_METHODS

# Module imports
from plane.db.models import APIToken, User, WorkspaceMember
from plane.utils.service_account import is_delegate_account, is_service_account

SERVICE_ACCOUNT_READ_ONLY_MESSAGE = "Bot tokens created in God Mode are read-only."

# Bot tokens for MCP act on behalf of the person named in this header (their e-mail)
ACT_AS_HEADER = "X-Plane-Act-As"
ACT_AS_MISSING_MESSAGE = (
    f"Bot tokens for MCP act on behalf of a person: send their e-mail in the {ACT_AS_HEADER} header."
)
ACT_AS_UNKNOWN_MESSAGE = f"The person in {ACT_AS_HEADER} is not an active member of this workspace."
ACT_AS_WORKSPACE_MESSAGE = "This bot token works only in the workspace it was created for."
ACT_AS_WRITE_MESSAGE = "Bot tokens for MCP can only create, change and delete work items and add comments."

_UUID = r"[0-9a-fA-F-]{36}"
_WORKSPACE_PATH = re.compile(r"^/api/v1/workspaces/(?P<slug>[^/]+)/")
_WORK_ITEMS = rf"^/api/v1/workspaces/[^/]+/projects/{_UUID}/(?:work-items|issues)/"
# what a bot token for MCP may change: method -> paths
_ACT_AS_WRITES = {
    "POST": re.compile(rf"{_WORK_ITEMS}(?:{_UUID}/comments/)?$"),
    "PATCH": re.compile(rf"{_WORK_ITEMS}{_UUID}/$"),
    "DELETE": re.compile(rf"{_WORK_ITEMS}{_UUID}/$"),
}


class APIKeyAuthentication(authentication.BaseAuthentication):
    """
    Authentication with an API Key
    """

    www_authenticate_realm = "api"
    media_type = "application/json"
    auth_header_name = "X-Api-Key"

    def get_api_token(self, request):
        return request.headers.get(self.auth_header_name)

    def get_active_token(self, token):
        try:
            api_token = APIToken.objects.select_related("user", "workspace").get(
                Q(Q(expired_at__gt=timezone.now()) | Q(expired_at__isnull=True)),
                token=token,
                is_active=True,
                user__is_active=True,
            )
        except APIToken.DoesNotExist:
            raise AuthenticationFailed("Given API token is not valid")

        # save api token last used
        api_token.last_used = timezone.now()
        api_token.save(update_fields=["last_used"])
        return api_token

    def validate_api_token(self, token):
        api_token = self.get_active_token(token)
        return (api_token.user, api_token.token)

    def authenticate(self, request):
        token = self.get_api_token(request=request)
        if not token:
            return None

        # Validate the API token
        api_token = self.get_active_token(token)
        user = api_token.user

        # Mark the underlying Django request, which is the one APITokenLogMiddleware sees
        getattr(request, "_request", request).api_key_authenticated = True

        # The service account is a member of every project, so its tokens may only read
        if is_service_account(user) and request.method not in SAFE_METHODS:
            raise PermissionDenied(SERVICE_ACCOUNT_READ_ONLY_MESSAGE)
        # A bot token for MCP runs every request as the person it names, with that person's permissions
        if is_delegate_account(user):
            user = self.acting_person(request, api_token)
        return user, api_token.token

    def acting_person(self, request, api_token):
        workspace = api_token.workspace
        match = _WORKSPACE_PATH.match(request.path)
        if workspace is None or match is None or match["slug"] != workspace.slug:
            raise PermissionDenied(ACT_AS_WORKSPACE_MESSAGE)
        if request.method not in SAFE_METHODS:
            allowed = _ACT_AS_WRITES.get(request.method)
            if allowed is None or not allowed.match(request.path):
                raise PermissionDenied(ACT_AS_WRITE_MESSAGE)

        email = (request.headers.get(ACT_AS_HEADER) or "").strip()
        if not email:
            raise PermissionDenied(ACT_AS_MISSING_MESSAGE)
        person = User.objects.filter(email__iexact=email, is_active=True, is_bot=False).first()
        if (
            person is None
            or not WorkspaceMember.objects.filter(workspace=workspace, member=person, is_active=True).exists()
        ):
            raise PermissionDenied(ACT_AS_UNKNOWN_MESSAGE)
        return person
