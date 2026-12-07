# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

import importlib
from unittest import mock

import pytest

from plane.app.serializers import ProfileSerializer
from plane.utils.language_codes import normalize_language_code

recode_migration = importlib.import_module("plane.db.migrations.0169_ukrainian_language_code_uk")


@pytest.mark.unit
class TestNormalizeLanguageCode:
    def test_the_old_ukrainian_code_is_uk(self):
        assert normalize_language_code("ua") == "uk"

    @pytest.mark.parametrize("language", ["uk", "pl", "pt-BR", "pl-x-podlaski", "", None])
    def test_other_codes_stay_as_they_are(self, language):
        assert normalize_language_code(language) == language


@pytest.mark.unit
class TestProfileLanguage:
    def test_the_old_ukrainian_code_is_saved_as_uk(self):
        assert ProfileSerializer().validate_language("ua") == "uk"

    def test_other_codes_are_saved_as_they_are(self):
        assert ProfileSerializer().validate_language("pl") == "pl"


@pytest.mark.unit
class TestRecodeMigration:
    def _apps(self):
        models = {name: mock.MagicMock() for name in ("Profile", "WorkspaceMemberInvite")}
        apps = mock.Mock()
        apps.get_model.side_effect = lambda app_label, name: models[name]
        return apps, models

    def test_forwards_moves_ua_to_uk_in_profiles_and_invites(self):
        apps, models = self._apps()
        recode_migration.forwards(apps, None)
        for model in models.values():
            model.objects.filter.assert_called_once_with(language="ua")
            model.objects.filter.return_value.update.assert_called_once_with(language="uk")

    def test_backwards_moves_uk_to_ua(self):
        apps, models = self._apps()
        recode_migration.backwards(apps, None)
        for model in models.values():
            model.objects.filter.assert_called_once_with(language="uk")
            model.objects.filter.return_value.update.assert_called_once_with(language="ua")
