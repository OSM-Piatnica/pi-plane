# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Language codes of the interface that have changed.

Pi-Plane codes Ukrainian ``uk`` (ISO 639-1); upstream Plane uses ``ua``, the country code. ``ua`` may still come in
(an old API client, a choice saved in a browser), so it is read as ``uk`` wherever a language code is accepted, and is
never stored or offered again.
"""

LEGACY_LANGUAGE_CODES = {"ua": "uk"}


def normalize_language_code(language):
    """The current code for a language code that may be a legacy one (``ua`` gives ``uk``); others come back as is."""
    if not isinstance(language, str):
        return language
    return LEGACY_LANGUAGE_CODES.get(language, language)
