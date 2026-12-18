/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { describe, expect, it, vi } from "vitest";
import { getLoadedDateFnsLocale, loadDateFnsLocale, subscribeToDateFnsLocales } from "@/hooks/date-fns-locale-store";

describe("date-fns locale store", () => {
  it("has no locale for English, which is bundled, and loads nothing for it", async () => {
    const listener = vi.fn();
    const unsubscribe = subscribeToDateFnsLocales(listener);
    await loadDateFnsLocale("en");
    expect(getLoadedDateFnsLocale("en")).toBeUndefined();
    expect(listener).not.toHaveBeenCalled();
    unsubscribe();
  });

  it("has nothing for a language before it is loaded, then the locale and one notification after", async () => {
    const listener = vi.fn();
    const unsubscribe = subscribeToDateFnsLocales(listener);
    expect(getLoadedDateFnsLocale("de")).toBeUndefined();
    // two requests at the same time fetch it once
    await Promise.all([loadDateFnsLocale("de"), loadDateFnsLocale("de")]);
    expect(getLoadedDateFnsLocale("de")?.code).toBe("de");
    expect(listener).toHaveBeenCalledTimes(1);
    // already loaded: no more work, no notification
    await loadDateFnsLocale("de");
    expect(listener).toHaveBeenCalledTimes(1);
    unsubscribe();
  });

  it("maps every language to the locale of its own date-fns code", async () => {
    const expected: Record<string, string> = {
      "zh-CN": "zh-CN",
      "zh-TW": "zh-TW",
      "pt-BR": "pt-BR",
      "pt-PT": "pt",
      "pl-x-podlaski": "pl",
      "vi-VN": "vi",
      "tr-TR": "tr",
      "ka-ge": "ka",
      fr: "fr",
    };
    type TLanguage = Parameters<typeof loadDateFnsLocale>[0];
    const languages = Object.keys(expected) as TLanguage[];
    await Promise.all(languages.map((language) => loadDateFnsLocale(language)));
    for (const language of languages) {
      expect(getLoadedDateFnsLocale(language)?.code).toBe(expected[language]);
    }
  });

  it("stops notifying a listener that unsubscribed", async () => {
    const listener = vi.fn();
    subscribeToDateFnsLocales(listener)();
    await loadDateFnsLocale("ja");
    expect(listener).not.toHaveBeenCalled();
  });
});
