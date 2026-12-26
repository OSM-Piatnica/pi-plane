# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The name a system work item type gets when it is created, in the language of the person who caused it.

The approval and review types are made on first use (the first acceptance), not by an admin, so a Polish workspace
would otherwise see "Approval" and "Review" in its project settings. The words are the ones the web app shows for
these kinds (`work_item_types.kinds` in `packages/i18n/src/locales/<language>/pi-extensions.json`). The name is
stored, like the names the type catalogue adds: an admin can rename it, and a language change later does not touch it.
Epic and Milestone are not here: Epic stays English in the app's glossary languages that keep it Latin, and Milestone
comes from the type catalogue, which has its own texts.
"""

# language (as in `CATALOGUE_LANGUAGES`, without the `pl-x-podlaski` alias) -> (approval, review)
_APPROVAL_REVIEW_NAMES = {
    "be": ("Зацвярджэнне", "Праверка"),
    "bg": ("Одобрение", "Преглед"),
    "cs": ("Schválení", "Revize"),
    "de": ("Genehmigung", "Prüfung"),
    "en": ("Approval", "Review"),
    "es": ("Aprobación", "Revisión"),
    "fr": ("Approbation", "Revue"),
    "id": ("Persetujuan", "Tinjauan"),
    "it": ("Approvazione", "Revisione"),
    "ja": ("承認", "レビュー"),
    "ka-ge": ("დამტკიცება", "განხილვა"),
    "ko": ("승인", "검토"),
    "nl": ("Goedkeuring", "Beoordeling"),
    "pl": ("Akceptacja", "Przegląd"),
    "pt-BR": ("Aprovação", "Revisão"),
    "pt-PT": ("Aprovação", "Revisão"),
    "ro": ("Aprobare", "Revizuire"),
    "ru": ("Одобрение", "Проверка"),
    "sk": ("Schválenie", "Revízia"),
    "sv": ("Godkännande", "Granskning"),
    "tr-TR": ("Onay", "İnceleme"),
    "uk": ("Затвердження", "Перевірка"),
    "vi-VN": ("Phê duyệt", "Xem xét"),
    "zh-CN": ("审批", "评审"),
    "zh-TW": ("核准", "審查"),
}
_KIND_INDEX = {"approval": 0, "review": 1}


def localized_kind_type_name(kind, language) -> str | None:
    """The name for a new type of this kind in the language; None for a kind without localized names.

    A language without names falls back to English, like the type catalogue.
    """

    index = _KIND_INDEX.get(str(kind))
    if index is None:
        return None
    # Imported here: the catalogue module imports `project_issue_types`, which imports this one
    from plane.utils.issue_type_catalogue import catalogue_language

    names = _APPROVAL_REVIEW_NAMES.get(catalogue_language(language)) or _APPROVAL_REVIEW_NAMES["en"]
    return names[index]
