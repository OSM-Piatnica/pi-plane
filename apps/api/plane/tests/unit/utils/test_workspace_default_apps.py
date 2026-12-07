# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Unit tests for the rules behind the default app per workspace role (E4); no database."""

import pytest

from plane.utils.app_rail import APP_RAIL_APP_KEYS
from plane.utils.workspace_default_apps import (
    APP_MIN_ROLES,
    APP_REQUIRED_FEATURES,
    default_app_for_role,
    is_app_usable_for_role,
    role_default_app_error,
    role_default_app_options,
    role_defaults,
)


class _Row:
    def __init__(self, role, app):
        self.role = role
        self.app = app


class _Manager:
    def __init__(self, rows):
        self.rows = rows

    def all(self):
        return self.rows


class _Workspace:
    def __init__(self, *rows):
        self.role_default_apps = _Manager(list(rows))


@pytest.mark.unit
class TestAppRules:
    def test_every_app_has_a_rule(self):
        assert set(APP_REQUIRED_FEATURES) == set(APP_RAIL_APP_KEYS)

    def test_projects_is_always_usable(self):
        for role in (20, 15, 5):
            assert is_app_usable_for_role("projects", role, [])

    def test_an_app_behind_a_switch_needs_it_on(self):
        assert not is_app_usable_for_role("lite", 5, [])
        assert is_app_usable_for_role("lite", 5, ["lite"])

    def test_initiatives_is_not_for_guests(self):
        assert APP_MIN_ROLES["initiatives"] == 15
        assert not is_app_usable_for_role("initiatives", 5, ["initiatives"])
        assert is_app_usable_for_role("initiatives", 15, ["initiatives"])
        assert is_app_usable_for_role("initiatives", 20, ["initiatives"])

    @pytest.mark.parametrize("app", ["demo_app", "", None, 3, "Lite"])
    def test_unknown_apps_are_not_usable(self, app):
        assert not is_app_usable_for_role(app, 20, ["lite", "initiatives"])

    def test_options_follow_the_switches_and_roles(self):
        assert role_default_app_options([]) == {"admin": ["projects"], "member": ["projects"], "guest": ["projects"]}
        assert role_default_app_options(["lite", "initiatives"]) == {
            "admin": ["projects", "lite", "initiatives"],
            "member": ["projects", "lite", "initiatives"],
            "guest": ["projects", "lite"],
        }
        assert role_default_app_options(["approvals"]) == {
            "admin": ["projects", "approvals"],
            "member": ["projects", "approvals"],
            "guest": ["projects", "approvals"],
        }


@pytest.mark.unit
class TestErrors:
    def test_none_clears_always(self):
        assert role_default_app_error(None, 5, []) is None

    def test_valid_app_has_no_error(self):
        assert role_default_app_error("lite", 5, ["lite"]) is None

    @pytest.mark.parametrize("app", ["demo_app", 3, ["lite"], ""])
    def test_unknown_app(self, app):
        assert role_default_app_error(app, 20, ["lite"]) == "Unknown app"

    def test_switched_off_app(self):
        assert role_default_app_error("lite", 20, []) == "This app is not enabled in the workspace"

    def test_app_not_for_the_role(self):
        assert role_default_app_error("initiatives", 5, ["initiatives"]) == "This app is not available for this role"


@pytest.mark.unit
class TestDefaults:
    def test_no_rows_means_no_defaults(self):
        assert role_defaults(_Workspace(), ["lite"]) == {"admin": None, "member": None, "guest": None}

    def test_stored_defaults_apply(self):
        workspace = _Workspace(_Row(5, "lite"), _Row(15, "projects"))
        assert role_defaults(workspace, ["lite"]) == {"admin": None, "member": "projects", "guest": "lite"}
        assert default_app_for_role(workspace, 5, ["lite"]) == "lite"
        assert default_app_for_role(workspace, 20, ["lite"]) is None

    def test_default_of_a_switched_off_app_reads_as_none(self):
        workspace = _Workspace(_Row(5, "lite"))
        assert role_defaults(workspace, []) == {"admin": None, "member": None, "guest": None}

    def test_cleared_row_is_none(self):
        assert role_defaults(_Workspace(_Row(5, None)), ["lite"])["guest"] is None

    def test_unknown_role_has_no_default(self):
        assert default_app_for_role(_Workspace(_Row(5, "lite")), 10, ["lite"]) is None
