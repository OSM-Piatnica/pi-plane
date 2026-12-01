# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

import hashlib
import secrets
import uuid
from urllib.parse import urlencode

from django.db import IntegrityError, transaction
from django.utils import timezone

from plane.authentication.adapter.error import AUTHENTICATION_ERROR_CODES, AuthenticationException
from plane.authentication.adapter.oauth import OauthAdapter
from plane.db.models import Account, User, WorkspaceMemberInvite
from plane.license.models import InstanceAdmin
from plane.utils.user_group_sync import sync_external_groups

from . import client
from .spec import OidcClaimsError

SESSION_NONCE = "oidc_nonce"
SESSION_VERIFIER = "oidc_verifier"
SESSION_PROVIDER = "oidc_provider"
SESSION_SURFACE = "oidc_surface"


def callback_url(request, key):
    # One callback for every surface (app and spaces), so that a single redirect URI is registered at the provider
    return f"{'https' if request.is_secure() else 'http'}://{request.get_host()}/auth/oidc/{key}/callback/"


def _error(code, payload=None):
    return AuthenticationException(
        error_code=AUTHENTICATION_ERROR_CODES[code], error_message=code, payload=payload or {}
    )


class OidcProvider(OauthAdapter):
    """Signs people in through any provider described by an OidcProviderSpec."""

    def __init__(self, request, spec, code=None, state=None, callback=None):
        self.spec = spec
        self.config = spec.load_config()
        if not spec.is_configured(self.config):
            raise _error("OIDC_NOT_CONFIGURED")
        self.issuer = spec.issuer(self.config)
        redirect_uri = callback_url(request, spec.key)
        super().__init__(
            request,
            spec.key,
            self.config["CLIENT_ID"],
            spec.request_scopes(self.config),
            redirect_uri,
            None,
            None,
            None,
            self.config["CLIENT_SECRET"],
            code,
            callback=callback,
        )
        self.state = state
        # Only held for the length of this sign-in, to read the person's groups once they are let in
        self._provider_access_token = None
        # Only held for the length of this sign-in, for the spec's after_sign_in (the Microsoft To Do connection)
        self._token_response = None
        # The user an existing account is being linked to (see find_existing_user); None for everybody else
        self.linking_user = None
        # Runs once the sign-in has committed, so that nothing is queued for a user that the rollback then removes
        if callback:
            self.callback = lambda user, is_signup, request: transaction.on_commit(
                lambda: callback(user, is_signup, request)
            )

    def authentication_error_code(self):
        return "OIDC_PROVIDER_ERROR"

    def _discovery(self):
        try:
            return client.get_discovery(self.issuer)
        except client.OidcProtocolError as exc:
            self.logger.warning("Discovery failed for %s: %s", self.provider, exc)
            raise _error("OIDC_PROVIDER_ERROR")

    def get_auth_url(self):
        """Where to send the browser; the nonce and PKCE verifier of this sign-in are kept in the session."""
        discovery = self._discovery()
        verifier, challenge = client.new_pkce_pair()
        nonce = secrets.token_urlsafe(32)
        self.request.session[SESSION_NONCE] = nonce
        self.request.session[SESSION_VERIFIER] = verifier
        self.request.session[SESSION_PROVIDER] = self.provider
        params = {
            "client_id": self.client_id,
            "response_type": "code",
            "scope": self.scope,
            "redirect_uri": self.redirect_uri,
            "state": self.state,
            "nonce": nonce,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
        }
        return f"{discovery['authorization_endpoint']}?{urlencode(params)}"

    def set_token_data(self):
        nonce = self.request.session.pop(SESSION_NONCE, None)
        verifier = self.request.session.pop(SESSION_VERIFIER, None)
        if self.request.session.pop(SESSION_PROVIDER, None) != self.provider or not (nonce and verifier):
            raise _error("OIDC_PROVIDER_ERROR")
        discovery = self._discovery()
        try:
            token_response = client.exchange_code(
                discovery,
                client_id=self.client_id,
                client_secret=self.client_secret,
                code=self.code,
                redirect_uri=self.redirect_uri,
                code_verifier=verifier,
            )
            claims = client.validate_id_token(
                token_response.get("id_token"),
                discovery=discovery,
                issuer=self.issuer,
                client_id=self.client_id,
                nonce=nonce,
            )
        except client.OidcProtocolError as exc:
            # The message holds the stage and, for a refusal, the provider's own error code and description only
            self.logger.warning("Sign-in with %s refused: %s", self.provider, exc)
            raise _error("OIDC_PROVIDER_ERROR")
        # Only who the person is gets kept: the tokens are not needed after this point, except the one that reads groups
        if self.spec.reads_groups(self.config):
            self._provider_access_token = token_response.get("access_token")
        self._token_response = token_response
        super().set_token_data({"claims": claims})

    def set_user_data(self):
        claims = self.token_data["claims"]
        try:
            self.spec.validate_claims(claims, self.config)
            identity = self.spec.map_claims(claims)
        except OidcClaimsError as exc:
            self.logger.warning("Sign-in with %s refused: claims not accepted (%s)", self.provider, exc.code)
            raise _error(exc.code)
        email = self.sanitize_email(identity.email)
        allowed = [d.strip().lower().lstrip("@") for d in (self.config.get("ALLOWED_EMAIL_DOMAINS") or "").split(",")]
        allowed = [d for d in allowed if d]
        if allowed and email.rsplit("@", 1)[-1] not in allowed:
            raise _error("OIDC_EMAIL_DOMAIN_NOT_ALLOWED", {"email": email})
        super().set_user_data(
            {
                "email": email,
                "user": {
                    "first_name": identity.first_name,
                    "last_name": identity.last_name,
                    "display_name": identity.display_name,
                    "provider_id": self._binding_id(identity.subject),
                    "is_password_autoset": True,
                },
            }
        )

    def _binding_id(self, subject):
        """What the account is bound to: the subject at this issuer (a subject alone is only unique per issuer)."""
        if not self.spec.scope_subject_to_issuer:
            return subject
        bound = f"{self.issuer}|{subject}"
        # provider_account_id holds 255 characters
        return bound if len(bound) <= 255 else f"sha256:{hashlib.sha256(bound.encode()).hexdigest()}"

    def authenticate(self):
        self.set_token_data()
        self.set_user_data()
        try:
            # The user, the binding and the profile are created together or not at all
            with transaction.atomic():
                user = self.complete_login_or_signup()
                self._sync_groups(user)
                self._after_sign_in(user)
                return user
        except IntegrityError as exc:
            # A concurrent sign-in of the same person won the race
            # only the primary message of the database: its detail would quote the values (email addresses)
            reason = getattr(getattr(exc.__cause__, "diag", None), "message_primary", type(exc).__name__)
            self.logger.warning("Sign-in with %s hit a database conflict: %s", self.provider, reason)
            raise _error("OIDC_PROVIDER_ERROR")

    def _sync_groups(self, user):
        """Mirror the person's groups at the provider; a failure here never stops them signing in."""
        if not self.spec.group_source or not self.spec.reads_groups(self.config):
            return
        try:
            with transaction.atomic():
                groups = self.spec.fetch_groups(
                    access_token=self._provider_access_token,
                    email=self.user_data["email"],
                    claims=self.token_data["claims"],
                    config=self.config,
                )
                sync_external_groups(user, self.spec.group_source, groups)
        except Exception as exc:  # noqa: BLE001 - signing in matters more than the groups
            self.logger.warning("Groups of a %s sign-in not mirrored: %s", self.provider, type(exc).__name__)
        finally:
            self._provider_access_token = None

    # ---- hooks of Adapter.complete_login_or_signup ---------------------------------------------------------------
    def find_existing_user(self, email):
        """The person's account, found by who they are at the provider.

        An address alone never takes over an account: one that has no identity at this provider is linked only when the
        administrator allowed it (``<KEY>_LINK_EXISTING_ACCOUNTS``), because anybody could have registered that address
        with a password of their own before the real owner signed in. An account bound to a different identity of this
        provider is never taken over.
        """
        subject = self.user_data["user"]["provider_id"]
        account = (
            Account.objects.filter(provider=self.provider, provider_account_id=subject).select_related("user").first()
        )
        if account:
            return account.user
        user = User.objects.filter(email=email).first()
        if not user:
            return None
        if Account.objects.filter(user=user, provider=self.provider).exists():
            raise _error("OIDC_IDENTITY_MISMATCH", {"email": email})
        if self.config.get("LINK_EXISTING_ACCOUNTS") != "1":
            self.logger.warning("Sign-in with %s refused: the account exists and is not linked", self.provider)
            raise _error("OIDC_ACCOUNT_LINK_REQUIRED", {"email": email})
        self.linking_user = user
        return user

    def check_signup(self, email):
        """Signing up through a provider is governed by its own setting, not by the one for email sign-up."""
        if self.config.get("ENABLE_SIGNUP") == "0" and not WorkspaceMemberInvite.objects.filter(email=email).exists():
            self.logger.warning("Sign up is disabled for %s and invite is not present", self.provider)
            raise _error("SIGNUP_DISABLED", {"email": email})

    def check_sync_enabled(self):
        return self.config.get("SYNC") == "1"

    def create_update_account(self, user):
        """Records which identity at the provider the user is. No token of the provider is kept.

        A binding is never moved to another user; linking an existing account also takes it over for the provider: the
        password somebody may have set on it before is replaced, so only the provider can open it from now on. The one
        exception is an instance admin, who keeps the password because god mode only accepts it.
        """
        subject = self.user_data["user"]["provider_id"]
        account = Account.objects.filter(provider=self.provider, provider_account_id=subject).first()
        if account:
            if account.user_id != user.id:
                raise _error("OIDC_IDENTITY_MISMATCH")
            account.last_connected_at = timezone.now()
            account.save(update_fields=["last_connected_at", "updated_at"])
            return
        Account.objects.create(
            user=user,
            provider=self.provider,
            provider_account_id=subject,
            access_token="",
            last_connected_at=timezone.now(),
        )
        if self.linking_user is not None:
            user.is_email_verified = True
            update_fields = ["is_email_verified"]
            # God mode has no single sign-on: an instance admin signs in there with email and password only, so
            # replacing it would lock them out. Their account was set up by whoever installed the instance, not
            # registered ahead of its owner, which is the case the replacement guards against.
            if not InstanceAdmin.objects.filter(user=user).exists():
                user.set_password(uuid.uuid4().hex)
                user.is_password_autoset = True
                update_fields += ["password", "is_password_autoset"]
            user.save(update_fields=update_fields)

    def _after_sign_in(self, user):
        """The spec's own step once the person is let in; a failure here never stops them signing in."""
        try:
            with transaction.atomic():
                self.spec.after_sign_in(
                    user,
                    token_response=self._token_response or {},
                    claims=self.token_data["claims"],
                    config=self.config,
                )
        except Exception as exc:  # noqa: BLE001 - signing in matters more
            self.logger.warning("After sign-in step of %s failed: %s", self.provider, type(exc).__name__)
        finally:
            self._token_response = None
