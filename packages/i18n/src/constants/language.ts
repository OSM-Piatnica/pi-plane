/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * Modified by Okręgowa Spółdzielnia Mleczarska w Piątnicy in 2026.
 * See the LICENSE file for details.
 */

import type { TLanguage, ILanguageOption } from "../types";

export const FALLBACK_LANGUAGE: TLanguage = "en";

export const SUPPORTED_LANGUAGES: ILanguageOption[] = [
  { label: "English", value: "en" },
  { label: "Français", value: "fr" },
  { label: "Español", value: "es" },
  { label: "日本語", value: "ja" },
  { label: "简体中文", value: "zh-CN" },
  { label: "繁體中文", value: "zh-TW" },
  { label: "Русский", value: "ru" },
  { label: "Italiano", value: "it" },
  { label: "Čeština", value: "cs" },
  { label: "Slovenčina", value: "sk" },
  { label: "Deutsch", value: "de" },
  { label: "Українська", value: "uk" },
  { label: "Polski", value: "pl" },
  { label: "Podlaski", value: "pl-x-podlaski" },
  { label: "한국어", value: "ko" },
  { label: "Português (Brasil)", value: "pt-BR" },
  { label: "Português (Portugal)", value: "pt-PT" },
  { label: "Bahasa Indonesia", value: "id" },
  { label: "Română", value: "ro" },
  { label: "Tiếng Việt", value: "vi-VN" },
  { label: "Türkçe", value: "tr-TR" },
  { label: "ქართული", value: "ka-ge" },
  { label: "Nederlands", value: "nl" },
  { label: "Български", value: "bg" },
  { label: "Беларуская", value: "be" },
  { label: "Svenska", value: "sv" },
];

// i18next canonicalizes tags (ka-GE), but profiles and locale directories use Plane's codes (ka-ge).
export const LANGUAGE_BY_TAG = new Map(
  SUPPORTED_LANGUAGES.map(({ value }) => [Intl.getCanonicalLocales(value)[0], value])
);

/** Plane's code for the language i18next reports, which may be the canonical tag (`ka-GE` gives `ka-ge`). */
export const toLanguageCode = (tag: string): string => LANGUAGE_BY_TAG.get(tag) ?? tag;

export const LANGUAGE_STORAGE_KEY = "userLanguage";

// Codes a language had before; they may still come in (a choice saved in the browser, an old API client).
// Pi-Plane codes Ukrainian "uk" (ISO 639-1); upstream Plane uses "ua", the country code.
const LEGACY_LANGUAGE_CODES: Record<string, TLanguage> = {
  ua: "uk",
};

/** The current code for a language code that may be a legacy one (`ua` gives `uk`); other codes come back as they are. */
export const normalizeLanguageCode = (code: string): string => LEGACY_LANGUAGE_CODES[code] ?? code;

/**
 * Inline script for the document head: sets `<html lang>` to the saved language before the first paint. The static
 * `lang="en"` of the HTML shell would otherwise make a browser treat the page as English at load time and offer to
 * translate (or silently translate) already-localised text, e.g. the Polish month "sty" into "chlew".
 */
export const LANGUAGE_PRELOAD_SCRIPT = `try{var l=localStorage.getItem(${JSON.stringify(LANGUAGE_STORAGE_KEY)});l=${JSON.stringify(LEGACY_LANGUAGE_CODES)}[l]||l;if(${JSON.stringify(SUPPORTED_LANGUAGES.map((language) => language.value))}.indexOf(l)>-1)document.documentElement.lang=l}catch(e){}`;
