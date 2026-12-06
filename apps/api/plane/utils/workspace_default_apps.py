# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The default app of a workspace role (roadmap E4).

A workspace admin picks, for each workspace role, the app people land in when they have not chosen a default app
themselves (``WorkspaceUserProperties.default_app``). The landing itself is decided in the web app; this module
decides which apps a role may be given and what applies to a person. See ``docs/app-rail.md``.

The rules mirror the ``isEnabled`` predicates of the web app's rail registry (``apps/web/components/app-rail/
registry.ts``): an app behind a feature switch needs the switch on, and Initiatives is not for guests. A unit test of
the web app compares the app keys; keep the two in step when an app is added.
"""

from plane.utils.app_rail import APP_RAIL_APP_KEYS
from plane.utils.workspace_features import enabled_workspace_feature_keys

ROLE_ADMIN = 20
ROLE_MEMBER = 15
ROLE_GUEST = 5

# role name used in the API -> workspace role value
DEFAULT_APP_ROLES = {"admin": ROLE_ADMIN, "member": ROLE_MEMBER, "guest": ROLE_GUEST}

# app -> the workspace feature that has to be switched on for it (none for Projects)
APP_REQUIRED_FEATURES = {
    "projects": None,
    "lite": "lite",
    "initiatives": "initiatives",
    "approvals": "approvals",
    "wiki": "wiki",
}

# app -> the lowest workspace role that may use it (every role when missing)
APP_MIN_ROLES = {"initiatives": ROLE_MEMBER, "wiki": ROLE_MEMBER}


def is_app_usable_for_role(app, role, enabled_features):
    """Whether people of ``role`` can open ``app`` in a workspace with the features ``enabled_features`` switched on."""
    if app not in APP_RAIL_APP_KEYS:
        return False
    required_feature = APP_REQUIRED_FEATURES.get(app)
    if required_feature is not None and required_feature not in enabled_features:
        return False
    return role >= APP_MIN_ROLES.get(app, 0)


def role_default_app_options(enabled_features):
    """``{role name: [app, ...]}``: the apps each role may be given now, in the order of ``APP_RAIL_APP_KEYS``."""
    return {
        name: [app for app in APP_RAIL_APP_KEYS if is_app_usable_for_role(app, role, enabled_features)]
        for name, role in DEFAULT_APP_ROLES.items()
    }


def role_default_app_error(app, role, enabled_features):
    """Why ``app`` cannot be the default of ``role``, or None when it can. ``None`` as app (clear it) is always fine."""
    if app is None:
        return None
    if not isinstance(app, str) or app not in APP_RAIL_APP_KEYS:
        return "Unknown app"
    if not is_app_usable_for_role(app, role, enabled_features):
        required_feature = APP_REQUIRED_FEATURES.get(app)
        if required_feature is not None and required_feature not in enabled_features:
            return "This app is not enabled in the workspace"
        return "This app is not available for this role"
    return None


def stored_role_defaults(workspace):
    """``{role value: app or None}`` as stored, one query."""
    return {row.role: row.app for row in workspace.role_default_apps.all()}


def role_defaults(workspace, enabled_features=None):
    """``{role name: app or None}`` for the three roles: what applies now.

    A stored app that cannot be used any more (its feature was switched off later) reads as no default; the row is
    kept and applies again when the feature is switched back on.
    """
    if enabled_features is None:
        enabled_features = enabled_workspace_feature_keys(workspace)
    stored = stored_role_defaults(workspace)
    result = {}
    for name, role in DEFAULT_APP_ROLES.items():
        app = stored.get(role)
        result[name] = app if app is not None and is_app_usable_for_role(app, role, enabled_features) else None
    return result


def default_app_for_role(workspace, role, enabled_features=None):
    """The default app that applies to people of ``role``, or None."""
    for name, value in DEFAULT_APP_ROLES.items():
        if value == role:
            return role_defaults(workspace, enabled_features)[name]
    return None


def set_role_default_app(workspace, role, app):
    """Stores the default app of one role (None clears it). One row per workspace and role, updated in place; two
    admins saving a role that has no row yet can both try to create it, and the loser updates the other's row."""
    from django.db import IntegrityError, transaction

    from plane.db.models import WorkspaceRoleDefaultApp

    try:
        with transaction.atomic():
            WorkspaceRoleDefaultApp.objects.update_or_create(workspace=workspace, role=role, defaults={"app": app})
    except IntegrityError:
        WorkspaceRoleDefaultApp.objects.filter(workspace=workspace, role=role).update(app=app)
