# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The catalogue of ready-made work item types: Task, Bug, Story, Change request and Milestone.

Each entry brings a name, an icon, a description, a description template (the HTML the create form puts into the
description of a new work item of the type) and suggested custom properties. The catalogue is written in every
language of the web app: the texts are in `issue_type_catalogue_locales/<language>.json` (loaded once, on import),
with the same structure in every file; what does not depend on the language (key, kind, icon, property types) is
here. A type's name is stored in the language it was added in; a language the catalogue does not have gets English.

Adding an entry to a workspace never makes a second type of it:

- a `standard` entry is skipped when the workspace has a type with its name in any of the catalogue's languages;
- the Milestone entry is the workspace's system type of the `milestone` kind (`workspace_kind_type`), so it adopts
  the milestone type the workspace already has (and fills in its empty icon and template) instead of making
  another. `ensure_project_kind_type(project, "milestone")` then finds that same type.
"""

import json
from pathlib import Path

from django.db import transaction

from plane.db.models import IssueType, IssueTypeKind, IssueTypeProperty
from plane.utils.language_codes import normalize_language_code
from plane.utils.project_issue_types import workspace_kind_type

# The languages of the web app (`packages/i18n/src/locales`). Each has a file of texts in
# `issue_type_catalogue_locales/<language>.json` except the ones in LANGUAGE_ALIASES, which share the file of the
# language they are a variant of.
CATALOGUE_LANGUAGES = (
    "be",
    "bg",
    "cs",
    "de",
    "en",
    "es",
    "fr",
    "id",
    "it",
    "ja",
    "ka-ge",
    "ko",
    "nl",
    "pl",
    "pl-x-podlaski",
    "pt-BR",
    "pt-PT",
    "ro",
    "ru",
    "sk",
    "sv",
    "tr-TR",
    "uk",
    "vi-VN",
    "zh-CN",
    "zh-TW",
)
LANGUAGE_ALIASES = {"pl-x-podlaski": "pl"}
# The variant a bare base code gets when the catalogue has several (`pt` alone is Portuguese of Portugal); other base
# codes get their first variant in CATALOGUE_LANGUAGES
BASE_LANGUAGE_DEFAULTS = {"pt": "pt-PT"}
DEFAULT_LANGUAGE = "en"
LOCALES_DIR = Path(__file__).resolve().parent / "issue_type_catalogue_locales"

CREATED = "created"
EXISTS = "exists"
UPDATED = "updated"

TEXT = "text"
DROPDOWN = "dropdown"


def _icon(name, color, background_color):
    # The shape the logo validation of the type serializer accepts (#485): short texts only
    return {"in_use": "icon", "icon": {"name": name, "color": color, "background_color": background_color}}


# What does not depend on the language. `properties` lists the type of each suggested property; their titles,
# descriptions and dropdown options come from the locale files, in the same order.
_ENTRIES = (
    {
        "key": "task",
        "kind": IssueTypeKind.STANDARD,
        "logo_props": _icon("check_circle", "#3F76FF", "#EBF1FF"),
        "properties": (),
    },
    {
        "key": "bug",
        "kind": IssueTypeKind.STANDARD,
        "logo_props": _icon("bug_report", "#DC3E42", "#FFF0EF"),
        "properties": (DROPDOWN, TEXT, TEXT),
    },
    {
        "key": "story",
        "kind": IssueTypeKind.STANDARD,
        "logo_props": _icon("auto_stories", "#8E4EC6", "#F7EDFE"),
        "properties": (),
    },
    {
        "key": "change_request",
        "kind": IssueTypeKind.STANDARD,
        "logo_props": _icon("change_circle", "#F76B15", "#FFF1E7"),
        "properties": (TEXT, TEXT),
    },
    {
        "key": "milestone",
        "kind": IssueTypeKind.MILESTONE,
        "logo_props": _icon("diamond", "#30A46C", "#E9F9EE"),
        "properties": (),
    },
)


def text_languages() -> tuple:
    """The languages that have a file of texts."""

    return tuple(language for language in CATALOGUE_LANGUAGES if language not in LANGUAGE_ALIASES)


def load_locale_file(language) -> dict:
    with open(LOCALES_DIR / f"{language}.json", encoding="utf-8") as file:
        return json.load(file)


def _property(property_type, text):
    prop = {"title": text["title"], "property_type": property_type, "description": text.get("description", "")}
    if property_type == DROPDOWN:
        prop["options"] = list(text["options"])
        prop["select_mode"] = "single"
    return prop


def _entry_texts(entry, files) -> dict:
    texts = {}
    for language, data in files.items():
        text = data[entry["key"]]
        texts[language] = {
            "name": text["name"],
            "description": text["description"],
            "template": text["template"],
            "properties": [
                _property(property_type, prop) for property_type, prop in zip(entry["properties"], text["properties"])
            ],
        }
    return texts


def _build_catalogue():
    files = {language: load_locale_file(language) for language in text_languages()}
    return tuple(
        {
            "key": entry["key"],
            "kind": entry["kind"],
            "logo_props": entry["logo_props"],
            "text": _entry_texts(entry, files),
        }
        for entry in _ENTRIES
    )


CATALOGUE = _build_catalogue()
CATALOGUE_BY_KEY = {entry["key"]: entry for entry in CATALOGUE}
CATALOGUE_KEYS = tuple(CATALOGUE_BY_KEY)


_LANGUAGES_BY_LOWER = {language.lower(): language for language in CATALOGUE_LANGUAGES}


def catalogue_language(language) -> str:
    """The language of the texts for a language code; English when the catalogue has none in it.

    The web app's codes (`pt-BR`, `zh-TW`, `pl-x-podlaski`) map directly, in any case and with `_` or `-`. A code
    the catalogue does not have falls back to its base language (`pl-PL` gives `pl`; `pt` and `pt-AO` give `pt-PT`, as
    BASE_LANGUAGE_DEFAULTS says; otherwise the first variant in CATALOGUE_LANGUAGES), then to English. A variant in
    LANGUAGE_ALIASES gets the texts of its language. The old Ukrainian code `ua` is read as `uk`.
    """

    code = normalize_language_code(str(language or "").strip().lower().replace("_", "-"))
    match = _LANGUAGES_BY_LOWER.get(code)
    if match is None:
        base = code.split("-")[0]
        match = BASE_LANGUAGE_DEFAULTS.get(base) or next(
            (lang for lang in CATALOGUE_LANGUAGES if lang.lower().split("-")[0] == base), None
        )
    if match is None:
        return DEFAULT_LANGUAGE
    return LANGUAGE_ALIASES.get(match, match)


def entry_text(entry, language) -> dict:
    return entry["text"][catalogue_language(language)]


def _entry_names(entry) -> set:
    return {text["name"].lower() for text in entry["text"].values()}


def existing_type_for_entry(workspace_id, entry):
    """The workspace's type that stands for this entry, or None: the oldest active type of a system kind, or a type
    with the entry's name in any catalogue language."""

    if entry["kind"] != IssueTypeKind.STANDARD:
        return (
            IssueType.objects.filter(
                workspace_id=workspace_id, kind=entry["kind"], is_active=True, deleted_at__isnull=True
            )
            .order_by("created_at", "id")
            .first()
        )
    names = _entry_names(entry)
    for issue_type in IssueType.objects.filter(workspace_id=workspace_id, deleted_at__isnull=True).order_by(
        "created_at", "id"
    ):
        if issue_type.name.strip().lower() in names:
            return issue_type
    return None


def list_catalogue(workspace_id, language=DEFAULT_LANGUAGE) -> list:
    """Every entry in `language`, with the id of the workspace's type that already stands for it (or None)."""

    rows = []
    for entry in CATALOGUE:
        text = entry_text(entry, language)
        existing = existing_type_for_entry(workspace_id, entry)
        rows.append(
            {
                "key": entry["key"],
                "kind": str(entry["kind"]),
                "name": text["name"],
                "description": text["description"],
                "logo_props": entry["logo_props"],
                "description_template": text["template"],
                "properties": [dict(prop) for prop in text["properties"]],
                "existing_type_id": str(existing.id) if existing else None,
            }
        )
    return rows


def _add_properties(issue_type, properties, created_by_id=None) -> int:
    """Add the suggested properties the type does not have yet (by title); returns how many were added."""

    have = {
        title.lower()
        for title in IssueTypeProperty.objects.filter(issue_type=issue_type, deleted_at__isnull=True).values_list(
            "title", flat=True
        )
    }
    added = 0
    for prop in properties:
        if prop["title"].lower() in have:
            continue
        IssueTypeProperty.objects.create(
            workspace_id=issue_type.workspace_id,
            issue_type=issue_type,
            title=prop["title"],
            description=prop.get("description", ""),
            property_type=prop["property_type"],
            options=list(prop.get("options", [])),
            select_mode=prop.get("select_mode", "single"),
            created_by_id=created_by_id,
        )
        added += 1
    return added


def _add_system_kind_entry(workspace_id, entry, text, created_by_id):
    """The Milestone entry: the workspace's milestone type, made from the catalogue when there is none yet."""

    existing = existing_type_for_entry(workspace_id, entry)
    if existing is None:
        issue_type = workspace_kind_type(
            workspace_id,
            entry["kind"],
            created_by_id=created_by_id,
            name=text["name"],
            defaults={
                "description": text["description"],
                "logo_props": entry["logo_props"],
                "description_template": text["template"],
            },
        )
        # A type another request made while this one waited for the workspace lock is adopted below instead
        if issue_type.description_template == text["template"]:
            _add_properties(issue_type, text["properties"], created_by_id)
            return issue_type, CREATED
        existing = issue_type

    # Adopt the type the workspace has: fill in what an admin left empty, never overwrite what they set
    changed = []
    if not existing.logo_props:
        existing.logo_props = entry["logo_props"]
        changed.append("logo_props")
    if not (existing.description_template or "").strip():
        existing.description_template = text["template"]
        changed.append("description_template")
    if not (existing.description or "").strip():
        existing.description = text["description"]
        changed.append("description")
    if changed:
        existing.save(update_fields=[*changed, "updated_at"])
    added = _add_properties(existing, text["properties"], created_by_id)
    return existing, (UPDATED if changed or added else EXISTS)


def _add_standard_entry(workspace_id, entry, text, created_by_id):
    existing = existing_type_for_entry(workspace_id, entry)
    if existing is not None:
        return existing, EXISTS
    issue_type = IssueType.objects.create(
        workspace_id=workspace_id,
        name=text["name"],
        description=text["description"],
        logo_props=entry["logo_props"],
        description_template=text["template"],
        kind=entry["kind"],
        created_by_id=created_by_id,
    )
    _add_properties(issue_type, text["properties"], created_by_id)
    return issue_type, CREATED


def add_catalogue_types(workspace_id, keys=None, *, language=DEFAULT_LANGUAGE, created_by_id=None) -> list:
    """Add the catalogue entries `keys` (every entry when None) to the workspace.

    Returns `(key, issue_type, status)` per entry in catalogue order: `created`, `exists` (the workspace already has
    the type; nothing changed) or `updated` (the workspace's milestone type got the catalogue's icon, template or
    properties where it had none). Raises `ValueError` for an unknown key. The types are not linked to any project.
    """

    wanted = CATALOGUE_KEYS if keys is None else tuple(dict.fromkeys(keys))
    unknown = [key for key in wanted if key not in CATALOGUE_BY_KEY]
    if unknown:
        raise ValueError(f"Unknown catalogue entries: {', '.join(sorted(map(str, unknown)))}")

    results = []
    with transaction.atomic():
        for key in CATALOGUE_KEYS:
            if key not in wanted:
                continue
            entry = CATALOGUE_BY_KEY[key]
            text = entry_text(entry, language)
            if entry["kind"] == IssueTypeKind.STANDARD:
                issue_type, status = _add_standard_entry(workspace_id, entry, text, created_by_id)
            else:
                issue_type, status = _add_system_kind_entry(workspace_id, entry, text, created_by_id)
            results.append((key, issue_type, status))
    return results
