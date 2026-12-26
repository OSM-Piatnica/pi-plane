# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Procedure references (SPEC-04): which step of a procedure a work item carries out, and on which form.

A project that follows a written procedure turns on "Procedure references" (`Project.is_procedure_reference_enabled`).
Turning it on adds two text properties to the project's default work item type, found later by their `key`:

- `procedure_ref`, "Procedure step": the point of the procedure, such as `4.2.3`;
- `form_ref`, "Form": the form or system the step is done in, such as `F-12` or `PowerApps`.

They are ordinary custom properties (`IssueTypeProperty`): people fill them in on the work item, admins may rename
them, and their values are copied with the project. A type is shared by every project of the workspace that links it,
so the properties appear in those projects as well. The project also keeps the version of the procedure and a link
to its document (`procedure_version`, `procedure_url`), shown in its header.

The titles are stored data, not interface strings, so they are written once, in the language of the person who turns
the feature on (the type catalogue does the same, `plane.utils.issue_type_catalogue`); a language without its own
titles gets English.
"""

from urllib.parse import urlsplit

from django.db import IntegrityError, transaction
from django.db.models import Exists, F, Func, OuterRef, Q, TextField
from django.db.models.functions import Trim

from plane.db.models import IssuePropertyValue, IssueTypeProperty, ProjectIssueType
from plane.utils.issue_type_catalogue import catalogue_language

PROCEDURE_REF_KEY = "procedure_ref"
FORM_REF_KEY = "form_ref"
PROCEDURE_REFERENCE_KEYS = (PROCEDURE_REF_KEY, FORM_REF_KEY)

NO_DEFAULT_TYPE_CODE = "PROCEDURE_REFERENCES_NEED_DEFAULT_TYPE"
NO_DEFAULT_TYPE_MESSAGE = "Procedure references need work item types and a default work item type in the project"

# One pair of titles per language of the web app with its own texts (`catalogue_language` maps the others, such as
# `pl-x-podlaski`, onto these)
PROPERTY_TITLES = {
    "be": {PROCEDURE_REF_KEY: "Пункт працэдуры", FORM_REF_KEY: "Форма"},
    "bg": {PROCEDURE_REF_KEY: "Точка от процедурата", FORM_REF_KEY: "Формуляр"},
    "cs": {PROCEDURE_REF_KEY: "Bod procedury", FORM_REF_KEY: "Formulář"},
    "de": {PROCEDURE_REF_KEY: "Verfahrensschritt", FORM_REF_KEY: "Formular"},
    "en": {PROCEDURE_REF_KEY: "Procedure step", FORM_REF_KEY: "Form"},
    "es": {PROCEDURE_REF_KEY: "Punto del procedimiento", FORM_REF_KEY: "Formulario"},
    "fr": {PROCEDURE_REF_KEY: "Point de la procédure", FORM_REF_KEY: "Formulaire"},
    "id": {PROCEDURE_REF_KEY: "Butir prosedur", FORM_REF_KEY: "Formulir"},
    "it": {PROCEDURE_REF_KEY: "Punto della procedura", FORM_REF_KEY: "Modulo"},
    "ja": {PROCEDURE_REF_KEY: "手順の項目", FORM_REF_KEY: "様式"},
    "ka-ge": {PROCEDURE_REF_KEY: "პროცედურის პუნქტი", FORM_REF_KEY: "ფორმა"},
    "ko": {PROCEDURE_REF_KEY: "절차 항목", FORM_REF_KEY: "양식"},
    "nl": {PROCEDURE_REF_KEY: "Procedurestap", FORM_REF_KEY: "Formulier"},
    "pl": {PROCEDURE_REF_KEY: "Punkt procedury", FORM_REF_KEY: "Formularz"},
    "pt-BR": {PROCEDURE_REF_KEY: "Item do procedimento", FORM_REF_KEY: "Formulário"},
    "pt-PT": {PROCEDURE_REF_KEY: "Ponto do procedimento", FORM_REF_KEY: "Formulário"},
    "ro": {PROCEDURE_REF_KEY: "Punct din procedură", FORM_REF_KEY: "Formular"},
    "ru": {PROCEDURE_REF_KEY: "Пункт процедуры", FORM_REF_KEY: "Форма"},
    "sk": {PROCEDURE_REF_KEY: "Bod procedúry", FORM_REF_KEY: "Formulár"},
    "sv": {PROCEDURE_REF_KEY: "Rutinsteg", FORM_REF_KEY: "Formulär"},
    "tr-TR": {PROCEDURE_REF_KEY: "Prosedür maddesi", FORM_REF_KEY: "Form"},
    "uk": {PROCEDURE_REF_KEY: "Пункт процедури", FORM_REF_KEY: "Форма"},
    "vi-VN": {PROCEDURE_REF_KEY: "Mục quy trình", FORM_REF_KEY: "Biểu mẫu"},
    "zh-CN": {PROCEDURE_REF_KEY: "程序条款", FORM_REF_KEY: "表单"},
    "zh-TW": {PROCEDURE_REF_KEY: "程序條款", FORM_REF_KEY: "表單"},
}


def property_titles(language) -> dict:
    """The titles of the two properties in `language`, English when there are none in it."""

    return PROPERTY_TITLES.get(catalogue_language(language), PROPERTY_TITLES["en"])


def _all_titles(key) -> set:
    return {titles[key].lower() for titles in PROPERTY_TITLES.values()}


def project_default_type_id(project_id):
    """The id of the type new work items of the project get, or None (no types or no default)."""

    return (
        ProjectIssueType.objects.filter(
            project_id=project_id,
            is_default=True,
            deleted_at__isnull=True,
            issue_type__is_active=True,
            issue_type__deleted_at__isnull=True,
        )
        .values_list("issue_type_id", flat=True)
        .first()
    )


def can_enable(project) -> bool:
    """Whether the project has somewhere to put the properties: work item types on and a default type."""

    return bool(project.is_issue_type_enabled) and project_default_type_id(project.id) is not None


def _free_title(issue_type_id, title) -> str:
    taken = {
        name.lower()
        for name in IssueTypeProperty.objects.filter(issue_type_id=issue_type_id, deleted_at__isnull=True).values_list(
            "title", flat=True
        )
    }
    if title.lower() not in taken:
        return title
    number = 2
    while f"{title} ({number})".lower() in taken:
        number += 1
    return f"{title} ({number})"


def ensure_procedure_reference_properties(project, *, language=None, created_by_id=None) -> dict:
    """Make sure the default type of the project has both properties; returns `{key: property}`.

    A property that already has the key is kept as it is (switched back on when an admin switched it off). A text
    property without a key whose title is one of the feature's titles in any language is adopted: it gets the key,
    so the values people already typed into it count. Otherwise a new text property is added, titled in `language`
    (a title another property of the type uses gets a number). Returns `{}` when the project has no default type.
    """

    issue_type_id = project_default_type_id(project.id)
    if issue_type_id is None:
        return {}
    titles = property_titles(language)
    result = {}
    with transaction.atomic():
        for key in PROCEDURE_REFERENCE_KEYS:
            existing = IssueTypeProperty.objects.filter(
                issue_type_id=issue_type_id, key=key, deleted_at__isnull=True
            ).first()
            if existing is None:
                existing = next(
                    (
                        prop
                        for prop in IssueTypeProperty.objects.filter(
                            issue_type_id=issue_type_id,
                            key__isnull=True,
                            property_type="text",
                            deleted_at__isnull=True,
                        ).order_by("created_at")
                        if prop.title.strip().lower() in _all_titles(key)
                    ),
                    None,
                )
                if existing is not None:
                    existing.key = key
                    existing.save(update_fields=["key", "updated_at"])
            if existing is None:
                try:
                    with transaction.atomic():
                        existing = IssueTypeProperty.objects.create(
                            workspace_id=project.workspace_id,
                            issue_type_id=issue_type_id,
                            key=key,
                            title=_free_title(issue_type_id, titles[key]),
                            property_type="text",
                            created_by_id=created_by_id,
                        )
                except IntegrityError:
                    # Another request added it in the meantime
                    existing = IssueTypeProperty.objects.get(
                        issue_type_id=issue_type_id, key=key, deleted_at__isnull=True
                    )
            elif not existing.is_active:
                existing.is_active = True
                existing.save(update_fields=["is_active", "updated_at"])
            result[key] = existing
    return result


def clean_reference(value):
    """A stored value as the text a chip or a filter shows, or None when there is nothing to show."""

    if value is None or isinstance(value, (dict, list, bool)):
        return None
    text = str(value).strip()
    return text or None


def project_procedure_references(project_id) -> dict:
    """`{work item id: {"procedure_ref": text, "form_ref": text}}` for the work items of the project that have one.

    Only a value of a property of the work item's own type counts (a value left over from an earlier type is hidden
    everywhere else as well). Archived and deleted work items are left out; a missing value is None.
    """

    rows = IssuePropertyValue.objects.filter(
        project_id=project_id,
        deleted_at__isnull=True,
        property__key__in=PROCEDURE_REFERENCE_KEYS,
        property__deleted_at__isnull=True,
        property__is_active=True,
        issue__deleted_at__isnull=True,
        issue__archived_at__isnull=True,
    ).values_list("issue_id", "property__key", "property__issue_type_id", "issue__type_id", "value")
    references = {}
    for issue_id, key, property_type_id, issue_type_id, value in rows:
        if property_type_id != issue_type_id:
            continue
        text = clean_reference(value)
        if text is None:
            continue
        entry = references.setdefault(str(issue_id), {PROCEDURE_REF_KEY: None, FORM_REF_KEY: None})
        entry[key] = text
    return references


def procedure_reference_q(key, values) -> Q:
    """Work items whose property `key` (of their own type) holds one of `values`, compared as trimmed text."""

    wanted = [str(value).strip() for value in values if str(value).strip()]
    if key not in PROCEDURE_REFERENCE_KEYS or not wanted:
        return Q(pk__in=[])
    # The text of a JSON string (`#>> '{}'`), trimmed as the chip shows it
    text = Trim(Func(F("value"), template="(%(expressions)s #>> '{}')", output_field=TextField()))
    return Q(
        Exists(
            IssuePropertyValue.objects.annotate(reference_text=text).filter(
                reference_text__in=wanted,
                issue_id=OuterRef("pk"),
                property__key=key,
                property__issue_type_id=OuterRef("type_id"),
                property__deleted_at__isnull=True,
                deleted_at__isnull=True,
            )
        )
    )


PROCEDURE_URL_SCHEMES = ("http", "https")


def clean_procedure_url(value):
    """The link to the procedure's document, trimmed; None when empty. Raises `ValueError` unless it is http(s)."""

    text = str(value or "").strip()
    if not text:
        return None
    try:
        parts = urlsplit(text)
    except ValueError as exc:
        raise ValueError("Enter a valid link") from exc
    if parts.scheme.lower() not in PROCEDURE_URL_SCHEMES or not parts.netloc:
        raise ValueError("The link must start with http:// or https://")
    return text


def clean_procedure_version(value):
    """The version of the procedure, trimmed; None when empty."""

    text = str(value or "").strip()
    return text or None


def profile_language(user) -> str | None:
    """The interface language a person chose in their profile, which the seeded titles are written in."""

    from plane.db.models import Profile

    if user is None or not getattr(user, "is_authenticated", False):
        return None
    return Profile.objects.filter(user_id=user.id).values_list("language", flat=True).first()
