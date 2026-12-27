# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""
"Connect Microsoft To Do" in the profile settings (Connections): the person signs in to Microsoft once and allows
Pi-Plane to use their To Do. Signing in to Pi-Plane itself does not change. See ``docs/microsoft-todo.md``.

The redirect URI registered in Entra is ``<Pi-Plane address>/auth/microsoft-todo/callback/``.
"""

import logging
import secrets
from urllib.parse import parse_qsl, quote, urlencode, urlsplit, urlunsplit

from django.http import HttpResponseRedirect
from django.views import View

from plane.authentication.provider.oidc import client
from plane.authentication.utils.host import base_host
from plane.utils.path_validator import validate_next_path
from plane.utils.microsoft_todo.connection import get_todo_settings, store_connection

logger = logging.getLogger("plane.authentication")

LOGIN_ROOT = "https://login.microsoftonline.com"
ME_URL = "https://graph.microsoft.com/v1.0/me"
# User.Read: who connected (shown in the settings); Tasks.ReadWrite: their To Do; offline_access: a refresh token
SCOPES = "offline_access https://graph.microsoft.com/User.Read https://graph.microsoft.com/Tasks.ReadWrite"
SETTINGS_PATH = "/settings/profile/connections"

SESSION_STATE = "microsoft_todo_state"
SESSION_VERIFIER = "microsoft_todo_verifier"
SESSION_USER = "microsoft_todo_user"
# The page the person clicked "Connect" on; they come back to it
SESSION_NEXT = "microsoft_todo_next"
RESULT_PARAM = "microsoft_todo"


def callback_url(request):
    return f"{'https' if request.is_secure() else 'http'}://{request.get_host()}/auth/microsoft-todo/callback/"


def _back_to_settings(request, result, next_path=""):
    """Back to the page the person clicked "Connect" on (a safe relative path), else the Connections tab of the
    profile settings; ``result`` says how it went (the page shows it and opens the Connections tab)."""
    base = base_host(request=request, is_app=True).rstrip("/")
    _, _, path, query, _ = urlsplit(validate_next_path(next_path) or SETTINGS_PATH)
    params = [(key, value) for key, value in parse_qsl(query, keep_blank_values=True) if key != RESULT_PARAM]
    params.append((RESULT_PARAM, result))
    return HttpResponseRedirect(f"{base}{urlunsplit(('', '', path, urlencode(params), ''))}")


def _forget(request):
    for key in (SESSION_STATE, SESSION_VERIFIER, SESSION_USER, SESSION_NEXT):
        request.session.pop(key, None)


class MicrosoftTodoConnectEndpoint(View):
    """Sends the signed-in person to Microsoft to allow Pi-Plane to use their To Do."""

    def get(self, request):
        if not request.user.is_authenticated:
            return HttpResponseRedirect(base_host(request=request, is_app=True))
        next_path = validate_next_path(request.GET.get("next_path", ""))
        settings = get_todo_settings()
        if not settings.enabled:
            return _back_to_settings(request, "unavailable", next_path)

        state = secrets.token_urlsafe(32)
        verifier, challenge = client.new_pkce_pair()
        request.session[SESSION_STATE] = state
        request.session[SESSION_VERIFIER] = verifier
        request.session[SESSION_USER] = str(request.user.id)
        request.session[SESSION_NEXT] = next_path
        params = {
            "client_id": settings.client_id,
            "response_type": "code",
            "response_mode": "query",
            "redirect_uri": callback_url(request),
            "scope": SCOPES,
            "state": state,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
            # Suggests the person's own account; they can still pick another one
            "login_hint": request.user.email,
            "prompt": "select_account",
        }
        tenant = quote(settings.tenant_id, safe="")
        return HttpResponseRedirect(f"{LOGIN_ROOT}/{tenant}/oauth2/v2.0/authorize?{urlencode(params)}")


class MicrosoftTodoCallbackEndpoint(View):
    """Where Microsoft sends the browser back: keeps the person's refresh token and starts the first sync."""

    def get(self, request):
        expected_state = request.session.get(SESSION_STATE)
        verifier = request.session.get(SESSION_VERIFIER)
        user_id = request.session.get(SESSION_USER)
        next_path = request.session.get(SESSION_NEXT) or ""
        _forget(request)

        if not request.user.is_authenticated or (user_id and str(request.user.id) != user_id):
            return HttpResponseRedirect(base_host(request=request, is_app=True))
        state = request.GET.get("state") or ""
        if not (expected_state and verifier and secrets.compare_digest(state.encode(), expected_state.encode())):
            return _back_to_settings(request, "failed", next_path)
        if request.GET.get("error"):
            # access_denied: the person cancelled, or the tenant does not let them consent
            logger.info("Microsoft To Do: connecting refused by Microsoft (%s)", request.GET.get("error"))
            return _back_to_settings(request, "denied", next_path)
        settings = get_todo_settings()
        code = request.GET.get("code")
        if not settings.enabled or not code:
            return _back_to_settings(request, "failed", next_path)

        token_url = f"{LOGIN_ROOT}/{quote(settings.tenant_id, safe='')}/oauth2/v2.0/token"
        try:
            tokens = client.post_form(
                token_url,
                {
                    "grant_type": "authorization_code",
                    "code": code,
                    "redirect_uri": callback_url(request),
                    "client_id": settings.client_id,
                    "client_secret": settings.client_secret,
                    "code_verifier": verifier,
                    "scope": SCOPES,
                },
            )
            me = client.get_json_with_bearer(
                ME_URL, tokens.get("access_token") or "", params={"$select": "id,mail,userPrincipalName"}
            )
        except client.OidcProtocolError as exc:
            # Only the kind of failure, never Microsoft's text or a token
            logger.warning("Microsoft To Do: connecting failed (%s)", type(exc).__name__)
            return _back_to_settings(request, "failed", next_path)

        connection = store_connection(
            request.user,
            refresh_token=tokens.get("refresh_token"),
            object_id=me.get("id"),
            account_email=str(me.get("mail") or me.get("userPrincipalName") or ""),
        )
        if connection is None:
            return _back_to_settings(request, "failed", next_path)

        from plane.bgtasks.microsoft_todo_task import sync_microsoft_todo

        sync_microsoft_todo.delay(str(connection.id))
        return _back_to_settings(request, "connected", next_path)
