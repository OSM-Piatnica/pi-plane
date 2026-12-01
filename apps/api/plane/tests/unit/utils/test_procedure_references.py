# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The pure parts of procedure references (A4): titles per language, the link and version checks, chip texts."""

import pytest

from plane.utils.issue_type_catalogue import text_languages
from plane.utils.procedure_references import (
    FORM_REF_KEY,
    PROCEDURE_REF_KEY,
    PROPERTY_TITLES,
    clean_procedure_url,
    clean_procedure_version,
    clean_reference,
    property_titles,
)


@pytest.mark.unit
class TestTitles:
    def test_every_language_of_the_app_has_both_titles(self):
        assert set(PROPERTY_TITLES) == set(text_languages())
        for language, titles in PROPERTY_TITLES.items():
            assert set(titles) == {PROCEDURE_REF_KEY, FORM_REF_KEY}, language
            assert all(title.strip() and len(title) <= 255 for title in titles.values()), language
            assert titles[PROCEDURE_REF_KEY] != titles[FORM_REF_KEY], language

    @pytest.mark.parametrize(
        "language,form",
        [
            ("pl", "Formularz"),
            ("pl-PL", "Formularz"),
            ("pl-x-podlaski", "Formularz"),
            ("de", "Formular"),
            ("ua", "Форма"),
            ("pt", "Formulário"),
            ("xx", "Form"),
            (None, "Form"),
        ],
    )
    def test_the_language_of_the_person_picks_the_titles(self, language, form):
        assert property_titles(language)[FORM_REF_KEY] == form

    def test_polish_titles(self):
        assert property_titles("pl") == {PROCEDURE_REF_KEY: "Punkt procedury", FORM_REF_KEY: "Formularz"}


@pytest.mark.unit
class TestProcedureUrl:
    @pytest.mark.parametrize(
        "value", ["https://docs.example.com/demo", "http://intranet.example/demo?v=8#4.2", "HTTPS://docs.example.com"]
    )
    def test_http_and_https_links_are_kept(self, value):
        assert clean_procedure_url(value) == value

    def test_the_link_is_trimmed(self):
        assert clean_procedure_url("  https://docs.example.com/demo ") == "https://docs.example.com/demo"

    @pytest.mark.parametrize("value", [None, "", "   "])
    def test_an_empty_link_is_none(self, value):
        assert clean_procedure_url(value) is None

    @pytest.mark.parametrize(
        "value",
        [
            "javascript:alert(1)",
            "data:text/html,hello",
            "ftp://docs.example.com/demo",
            "file:///etc/passwd",
            "docs.example.com/demo",
            "https://",
            "//docs.example.com/demo",
            "http://[broken",
        ],
    )
    def test_other_links_are_refused(self, value):
        with pytest.raises(ValueError):
            clean_procedure_url(value)


@pytest.mark.unit
class TestTexts:
    @pytest.mark.parametrize("value,expected", [(" 8 ", "8"), ("", None), (None, None), ("v8.1", "v8.1")])
    def test_version(self, value, expected):
        assert clean_procedure_version(value) == expected

    @pytest.mark.parametrize(
        "value,expected",
        [("F-01", "F-01"), ("  F-01 ", "F-01"), ("", None), ("  ", None), (None, None), (12, "12"), ([], None)],
    )
    def test_reference(self, value, expected):
        assert clean_reference(value) == expected
