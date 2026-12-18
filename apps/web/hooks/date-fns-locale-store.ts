/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { Locale } from "date-fns";
// plane imports
import type { TLanguage } from "@plane/i18n";

// date-fns locales, used by the date pickers (react-day-picker) and the date formatting. Each one is its own chunk,
// fetched the first time its language is used: a user needs one of them, not all 24. English is bundled.
const DATE_FNS_LOCALE_LOADERS: Record<TLanguage, (() => Promise<Locale>) | undefined> = {
  en: undefined,
  fr: () => import("date-fns/locale/fr").then((m) => m.fr),
  es: () => import("date-fns/locale/es").then((m) => m.es),
  ja: () => import("date-fns/locale/ja").then((m) => m.ja),
  "zh-CN": () => import("date-fns/locale/zh-CN").then((m) => m.zhCN),
  "zh-TW": () => import("date-fns/locale/zh-TW").then((m) => m.zhTW),
  ru: () => import("date-fns/locale/ru").then((m) => m.ru),
  it: () => import("date-fns/locale/it").then((m) => m.it),
  cs: () => import("date-fns/locale/cs").then((m) => m.cs),
  sk: () => import("date-fns/locale/sk").then((m) => m.sk),
  de: () => import("date-fns/locale/de").then((m) => m.de),
  uk: () => import("date-fns/locale/uk").then((m) => m.uk),
  pl: () => import("date-fns/locale/pl").then((m) => m.pl),
  "pl-x-podlaski": () => import("date-fns/locale/pl").then((m) => m.pl),
  ko: () => import("date-fns/locale/ko").then((m) => m.ko),
  "pt-BR": () => import("date-fns/locale/pt-BR").then((m) => m.ptBR),
  "pt-PT": () => import("date-fns/locale/pt").then((m) => m.pt),
  id: () => import("date-fns/locale/id").then((m) => m.id),
  ro: () => import("date-fns/locale/ro").then((m) => m.ro),
  "vi-VN": () => import("date-fns/locale/vi").then((m) => m.vi),
  "tr-TR": () => import("date-fns/locale/tr").then((m) => m.tr),
  "ka-ge": () => import("date-fns/locale/ka").then((m) => m.ka),
  nl: () => import("date-fns/locale/nl").then((m) => m.nl),
  bg: () => import("date-fns/locale/bg").then((m) => m.bg),
  be: () => import("date-fns/locale/be").then((m) => m.be),
};

// the locales fetched so far, shared by all hook users; until a language is in here, English is used
const loadedDateFnsLocales = new Map<TLanguage, Locale>();
const pendingDateFnsLocales = new Set<TLanguage>();
const dateFnsLocaleListeners = new Set<() => void>();

export const subscribeToDateFnsLocales = (listener: () => void) => {
  dateFnsLocaleListeners.add(listener);
  return () => {
    dateFnsLocaleListeners.delete(listener);
  };
};

export const loadDateFnsLocale = async (language: TLanguage) => {
  const loader = DATE_FNS_LOCALE_LOADERS[language];
  if (!loader || loadedDateFnsLocales.has(language) || pendingDateFnsLocales.has(language)) return;
  pendingDateFnsLocales.add(language);
  try {
    loadedDateFnsLocales.set(language, await loader());
    dateFnsLocaleListeners.forEach((listener) => listener());
  } catch (error) {
    // stay on English; the next use of the language tries again
    console.error(`Failed to load the date locale for ${language}`, error);
  } finally {
    pendingDateFnsLocales.delete(language);
  }
};

/** The locale of a language once it has been fetched; `undefined` for English (bundled) and while it is loading. */
export const getLoadedDateFnsLocale = (language: TLanguage): Locale | undefined => loadedDateFnsLocales.get(language);
