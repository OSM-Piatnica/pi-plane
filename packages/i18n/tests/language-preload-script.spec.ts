/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { describe, expect, it } from "vitest";
import { LANGUAGE_PRELOAD_SCRIPT, LANGUAGE_STORAGE_KEY } from "../src/constants/language";

// The script runs in the browser head, before any bundle: evaluate it against a stub document and storage.
const run = (saved: string | null) => {
  const doc = { documentElement: { lang: "en" } };
  const storage = { getItem: (key: string) => (key === LANGUAGE_STORAGE_KEY ? saved : null) };
  new Function("document", "localStorage", LANGUAGE_PRELOAD_SCRIPT)(doc, storage);
  return doc.documentElement.lang;
};

describe("LANGUAGE_PRELOAD_SCRIPT", () => {
  it("sets the saved language", () => {
    expect(run("pl")).toBe("pl");
    expect(run("pl-x-podlaski")).toBe("pl-x-podlaski");
  });

  it("reads a legacy code as its current one", () => {
    expect(run("ua")).toBe("uk");
  });

  it("keeps the shell language when nothing or something unknown is saved", () => {
    expect(run(null)).toBe("en");
    expect(run("xx")).toBe("en");
  });

  it("does not throw when storage is unavailable", () => {
    const doc = { documentElement: { lang: "en" } };
    const storage = {
      getItem: () => {
        throw new Error("blocked");
      },
    };
    expect(() => new Function("document", "localStorage", LANGUAGE_PRELOAD_SCRIPT)(doc, storage)).not.toThrow();
    expect(doc.documentElement.lang).toBe("en");
  });
});
