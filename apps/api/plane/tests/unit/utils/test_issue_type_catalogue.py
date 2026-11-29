# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The catalogue of work item types: what each entry brings, and that adding it never makes a second type."""

import re
from io import StringIO
from pathlib import Path
from unittest import mock

import pytest
from django.core.management import call_command

from plane.app.serializers import IssueTypeSerializer
from plane.db.models import IssueType, IssueTypeKind, IssueTypeProperty, Project
from plane.utils.content_validator import validate_html_content
from plane.utils.issue_type_catalogue import (
    CATALOGUE,
    CATALOGUE_KEYS,
    CATALOGUE_LANGUAGES,
    CREATED,
    EXISTS,
    LANGUAGE_ALIASES,
    LOCALES_DIR,
    UPDATED,
    add_catalogue_types,
    catalogue_language,
    list_catalogue,
    load_locale_file,
    text_languages,
)
from plane.utils.issue_type_property import clean_property_list
from plane.utils.project_issue_types import ensure_project_kind_type


@pytest.mark.unit
class TestCatalogueContent:
    def test_the_entries(self):
        assert CATALOGUE_KEYS == ("task", "bug", "story", "change_request", "milestone")
        kinds = {entry["key"]: entry["kind"] for entry in CATALOGUE}
        assert kinds["milestone"] == IssueTypeKind.MILESTONE
        assert {kinds[key] for key in ("task", "bug", "story", "change_request")} == {IssueTypeKind.STANDARD}

    @pytest.mark.parametrize("entry", CATALOGUE, ids=lambda entry: entry["key"])
    def test_every_icon_passes_the_logo_validation(self, entry):
        assert IssueTypeSerializer().validate_logo_props(entry["logo_props"]) == entry["logo_props"]

    @pytest.mark.parametrize("entry", CATALOGUE, ids=lambda entry: entry["key"])
    @pytest.mark.parametrize("language", text_languages())
    def test_every_template_survives_the_sanitiser_and_every_property_is_valid(self, entry, language):
        text = entry["text"][language]
        is_valid, _error, sanitized = validate_html_content(text["template"])
        assert is_valid and sanitized == text["template"]
        assert len(clean_property_list(text["properties"])) == len(text["properties"])

    def test_suggested_properties(self):
        titles = {entry["key"]: [prop["title"] for prop in entry["text"]["en"]["properties"]] for entry in CATALOGUE}
        assert titles["bug"] == ["Severity", "Environment", "Steps to reproduce"]
        assert titles["change_request"] == ["Reason", "Impact"]
        types = {
            entry["key"]: [prop["property_type"] for prop in entry["text"]["en"]["properties"]] for entry in CATALOGUE
        }
        assert types["bug"] == ["dropdown", "text", "text"]
        assert CATALOGUE[1]["text"]["en"]["properties"][0]["options"] == ["Critical", "Major", "Minor", "Trivial"]

    def test_no_entry_is_the_default_type(self):
        assert all("is_default" not in entry for entry in CATALOGUE)
        assert all("is_default" not in row for row in _rows_without_workspace())

    @pytest.mark.parametrize(
        "language, expected",
        [
            ("pl", "pl"),
            ("pl-PL", "pl"),
            ("pl-x-podlaski", "pl"),
            ("en", "en"),
            ("de", "de"),
            ("de-AT", "de"),
            ("pt-BR", "pt-BR"),
            ("pt-PT", "pt-PT"),
            ("pt_pt", "pt-PT"),
            ("pt", "pt-PT"),
            ("pt-AO", "pt-PT"),
            ("zh-TW", "zh-TW"),
            ("zh-CN", "zh-CN"),
            ("tr-TR", "tr-TR"),
            ("tr", "tr-TR"),
            ("ka-ge", "ka-ge"),
            ("uk", "uk"),
            ("uk-UA", "uk"),
            ("ua", "uk"),
            ("vi-VN", "vi-VN"),
            ("xx", "en"),
            (None, "en"),
            ("", "en"),
        ],
    )
    def test_language(self, language, expected):
        assert catalogue_language(language) == expected

    @pytest.mark.parametrize("language", CATALOGUE_LANGUAGES)
    def test_every_app_language_has_its_own_texts(self, language):
        texts = catalogue_language(language)
        assert texts == LANGUAGE_ALIASES.get(language, language)
        assert all(texts in entry["text"] for entry in CATALOGUE)


def _rows_without_workspace():
    # list_catalogue without the database: no workspace has a type of any entry
    with mock.patch("plane.utils.issue_type_catalogue.existing_type_for_entry", return_value=None):
        return list_catalogue(None, "de")


_TAG = re.compile(r"</?[a-zA-Z0-9]+[^>]*>")


def _strings(node):
    if isinstance(node, str):
        yield node
    elif isinstance(node, dict):
        for value in node.values():
            yield from _strings(value)
    elif isinstance(node, list):
        for value in node:
            yield from _strings(value)


@pytest.mark.unit
class TestCatalogueLocaleFiles:
    """Every language file has the structure of the English one."""

    ENGLISH = load_locale_file("en")

    def test_one_file_per_language_and_no_other(self):
        files = sorted(path.stem for path in LOCALES_DIR.glob("*.json"))
        assert files == sorted(text_languages())
        assert set(LANGUAGE_ALIASES) <= set(CATALOGUE_LANGUAGES)
        assert all(target in text_languages() for target in LANGUAGE_ALIASES.values())

    def test_the_languages_are_the_web_apps(self):
        # The API test container holds apps/api only, so the web app's locales are looked for above this file
        candidates = (parent / "packages" / "i18n" / "src" / "locales" for parent in Path(__file__).resolve().parents)
        locales = next((path for path in candidates if path.is_dir()), None)
        if locales is None:
            pytest.skip("the web app's locales are not in this checkout")
        assert sorted(CATALOGUE_LANGUAGES) == sorted(path.name for path in locales.iterdir() if path.is_dir())

    @pytest.mark.parametrize("language", text_languages())
    def test_same_structure_as_english(self, language):
        data = load_locale_file(language)
        assert list(data) == list(self.ENGLISH) == list(CATALOGUE_KEYS)
        for key, english in self.ENGLISH.items():
            text = data[key]
            assert list(text) == list(english), key
            assert len(text["properties"]) == len(english["properties"]), key
            for prop, english_prop in zip(text["properties"], english["properties"]):
                assert list(prop) == list(english_prop), key
                assert len(prop.get("options", [])) == len(english_prop.get("options", [])), key
            assert _TAG.findall(text["template"]) == _TAG.findall(english["template"]), key

    @pytest.mark.parametrize("language", text_languages())
    def test_no_empty_or_padded_text(self, language):
        for value in _strings(load_locale_file(language)):
            assert value.strip() and value == value.strip(), repr(value)

    @pytest.mark.parametrize("language", text_languages())
    def test_titles_and_options_are_distinct_within_an_entry(self, language):
        # Suggested properties are matched by title (case-insensitive) when they are added
        for key, text in load_locale_file(language).items():
            titles = [prop["title"].lower() for prop in text["properties"]]
            assert len(titles) == len(set(titles)), key
            for prop in text["properties"]:
                options = [option.lower() for option in prop.get("options", [])]
                assert len(options) == len(set(options)), key

    def test_no_name_stands_for_two_entries(self):
        # A standard entry is skipped when the workspace has a type with its name in any language, compared like
        # `existing_type_for_entry` does: so a name must not belong to another entry in any language
        owner = {}
        for entry in CATALOGUE:
            for language, text in entry["text"].items():
                name = text["name"].lower()
                assert owner.setdefault(name, entry["key"]) == entry["key"], (language, text["name"])


@pytest.mark.unit
class TestAddCatalogueTypes:
    @pytest.mark.django_db
    def test_adds_every_entry_once(self, workspace, create_user):
        results = add_catalogue_types(workspace.id, created_by_id=create_user.id)
        assert [(key, status) for key, _type, status in results] == [(key, CREATED) for key in CATALOGUE_KEYS]
        bug = IssueType.objects.get(workspace=workspace, name="Bug")
        assert bug.kind == IssueTypeKind.STANDARD
        assert bug.logo_props["icon"]["name"] == "bug_report"
        assert bug.description_template.startswith("<h3>")
        assert list(IssueTypeProperty.objects.filter(issue_type=bug).values_list("title", "property_type")) == [
            ("Severity", "dropdown"),
            ("Environment", "text"),
            ("Steps to reproduce", "text"),
        ]

        again = add_catalogue_types(workspace.id, created_by_id=create_user.id)
        assert {status for _key, _type, status in again} == {EXISTS}
        assert IssueType.objects.filter(workspace=workspace).count() == len(CATALOGUE_KEYS)
        assert IssueTypeProperty.objects.filter(issue_type=bug).count() == 3

    @pytest.mark.django_db
    def test_task_is_an_ordinary_type(self, workspace):
        # Each project picks its default type; the workspace flag would be copied onto new project links
        add_catalogue_types(workspace.id)
        assert not IssueType.objects.filter(workspace=workspace, is_default=True).exists()

    @pytest.mark.django_db
    def test_a_type_with_the_name_in_another_language_counts_as_the_entry(self, workspace):
        bug = IssueType.objects.create(workspace=workspace, name="bug")
        [(key, issue_type, status)] = add_catalogue_types(workspace.id, ["bug"], language="pl")
        assert (key, issue_type.id, status) == ("bug", bug.id, EXISTS)
        assert not IssueType.objects.filter(workspace=workspace, name="Błąd").exists()
        assert list_catalogue(workspace.id, "pl")[1]["existing_type_id"] == str(bug.id)

    @pytest.mark.django_db
    def test_a_type_named_in_a_third_language_counts_as_the_entry(self, workspace):
        bug = IssueType.objects.create(workspace=workspace, name="Fehler ")
        [(_key, issue_type, status)] = add_catalogue_types(workspace.id, ["bug"], language="ja")
        assert (issue_type.id, status) == (bug.id, EXISTS)

    @pytest.mark.django_db
    def test_another_language(self, workspace):
        add_catalogue_types(workspace.id, ["bug", "milestone"], language="pt-BR")
        assert IssueType.objects.filter(workspace=workspace, name="Bug").exists()
        assert IssueType.objects.get(workspace=workspace, kind=IssueTypeKind.MILESTONE).name == "Marco"

    @pytest.mark.django_db
    def test_polish(self, workspace):
        add_catalogue_types(workspace.id, ["bug", "milestone"], language="pl")
        bug = IssueType.objects.get(workspace=workspace, name="Błąd")
        assert "Waga" in bug.properties.values_list("title", flat=True)
        assert IssueType.objects.get(workspace=workspace, kind=IssueTypeKind.MILESTONE).name == "Kamień milowy"

    @pytest.mark.django_db
    def test_unknown_keys_are_refused(self, workspace):
        with pytest.raises(ValueError):
            add_catalogue_types(workspace.id, ["task", "nope"])
        assert not IssueType.objects.filter(workspace=workspace).exists()


@pytest.mark.unit
class TestMilestoneEntryIsTheSystemType:
    @pytest.fixture
    def project(self, workspace, create_user):
        return Project.objects.create(
            name="Plan", identifier="PL", workspace=workspace, created_by=create_user, is_issue_type_enabled=True
        )

    @pytest.mark.django_db
    def test_the_catalogue_milestone_is_the_one_the_system_links(self, workspace, project):
        [(_key, milestone, status)] = add_catalogue_types(workspace.id, ["milestone"])
        assert status == CREATED
        assert milestone.kind == IssueTypeKind.MILESTONE
        assert ensure_project_kind_type(project, IssueTypeKind.MILESTONE).id == milestone.id
        assert IssueType.objects.filter(workspace=workspace, kind=IssueTypeKind.MILESTONE).count() == 1

    @pytest.mark.django_db
    def test_an_existing_milestone_type_is_adopted_not_doubled(self, workspace, project):
        system = ensure_project_kind_type(project, IssueTypeKind.MILESTONE)
        assert not system.logo_props and not system.description_template
        [(_key, milestone, status)] = add_catalogue_types(workspace.id, ["milestone"])
        assert (milestone.id, status) == (system.id, UPDATED)
        system.refresh_from_db()
        assert system.logo_props["icon"]["name"] == "diamond"
        assert system.description_template
        assert IssueType.objects.filter(workspace=workspace, kind=IssueTypeKind.MILESTONE).count() == 1
        # nothing left to fill in
        assert add_catalogue_types(workspace.id, ["milestone"])[0][2] == EXISTS

    @pytest.mark.django_db
    def test_what_an_admin_set_on_the_milestone_type_is_kept(self, workspace):
        logo = {"in_use": "emoji", "emoji": {"value": "128681"}}
        own = IssueType.objects.create(
            workspace=workspace,
            name="Gate",
            kind=IssueTypeKind.MILESTONE,
            logo_props=logo,
            description_template="<p>Ours</p>",
        )
        add_catalogue_types(workspace.id, ["milestone"])
        own.refresh_from_db()
        assert (own.name, own.logo_props, own.description_template) == ("Gate", logo, "<p>Ours</p>")

    @pytest.mark.django_db
    def test_a_standard_type_named_milestone_does_not_stop_the_entry(self, workspace):
        IssueType.objects.create(workspace=workspace, name="Milestone")
        [(_key, milestone, status)] = add_catalogue_types(workspace.id, ["milestone"])
        assert status == CREATED
        assert milestone.kind == IssueTypeKind.MILESTONE
        assert milestone.name == "Milestone work item"


@pytest.mark.unit
class TestSeedCommand:
    @pytest.mark.django_db
    def test_seeds_a_workspace(self, workspace):
        out = StringIO()
        call_command("seed_work_item_type_catalogue", workspace.slug, "--keys", "bug", "story", stdout=out)
        assert set(IssueType.objects.filter(workspace=workspace).values_list("name", flat=True)) == {"Bug", "Story"}
        assert "bug: created (Bug)" in out.getvalue()

    @pytest.mark.django_db
    def test_takes_every_app_language(self, workspace):
        out = StringIO()
        call_command(
            "seed_work_item_type_catalogue", workspace.slug, "--keys", "task", "--language", "zh-TW", stdout=out
        )
        assert IssueType.objects.filter(workspace=workspace, name="任務").exists()
