/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { describe, expect, it } from "vitest";
import { SUPPORTED_LANGUAGES, toLanguageCode } from "../src/constants/language";
import { i18nInstance, initPromise } from "../src/core/instance";

describe("loading a language", () => {
  it.each(SUPPORTED_LANGUAGES.map((language) => language.value))("shows %s in its own strings", async (language) => {
    await initPromise;
    await i18nInstance.changeLanguage(language);
    const own = (await import(`../src/locales/${language}/common.json`)) as { default: { cancel: string } };

    expect(toLanguageCode(i18nInstance.language)).toBe(language);
    expect(i18nInstance.t("cancel")).toBe(own.default.cancel);
  });
});
