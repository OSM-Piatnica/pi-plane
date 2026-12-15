# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The names system work item types get when they are created."""

import pytest

from plane.utils.issue_type_catalogue import CATALOGUE_LANGUAGES, LANGUAGE_ALIASES
from plane.utils.kind_type_names import _APPROVAL_REVIEW_NAMES, localized_kind_type_name


@pytest.mark.unit
class TestLocalizedKindTypeName:
    def test_every_language_of_the_app_has_names(self):
        languages = {LANGUAGE_ALIASES.get(language, language) for language in CATALOGUE_LANGUAGES}
        assert languages == set(_APPROVAL_REVIEW_NAMES)

    @pytest.mark.parametrize(
        "kind, language, expected",
        [
            ("approval", "pl", "Akceptacja"),
            ("review", "pl", "Przegląd"),
            ("approval", "pl-x-podlaski", "Akceptacja"),
            ("review", "de", "Prüfung"),
            ("approval", None, "Approval"),
            ("review", "xx", "Review"),
        ],
    )
    def test_name(self, kind, language, expected):
        assert localized_kind_type_name(kind, language) == expected

    @pytest.mark.parametrize("kind", ["epic", "milestone", "standard"])
    def test_other_kinds_have_no_localized_name(self, kind):
        assert localized_kind_type_name(kind, "pl") is None
