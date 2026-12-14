# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

import json

import pytest

from plane.license.management.commands.register_instance import Command


@pytest.fixture
def package_json(tmp_path, monkeypatch):
    (tmp_path / "package.json").write_text(json.dumps({"version": "2.3.5"}))
    monkeypatch.chdir(tmp_path)


@pytest.mark.unit
@pytest.mark.parametrize(
    "app_version,expected",
    [
        ("2.3.6", "2.3.6"),
        ("v2.3.6", "2.3.6"),
        ("2.3.6-pi.1", "2.3.6-pi.1"),
        ("  v2.3.6 ", "2.3.6"),
        ("canary", "canary"),
        ("vnext", "vnext"),
    ],
)
def test_app_version_wins_over_package_json(monkeypatch, package_json, app_version, expected):
    monkeypatch.setenv("APP_VERSION", app_version)
    assert Command().check_for_current_version() == expected


@pytest.mark.unit
@pytest.mark.parametrize("value", [None, "", "  "])
def test_package_json_is_the_fallback(monkeypatch, package_json, value):
    if value is None:
        monkeypatch.delenv("APP_VERSION", raising=False)
    else:
        monkeypatch.setenv("APP_VERSION", value)
    assert Command().check_for_current_version() == "2.3.5"
