/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import {
  getLiteBoardColumnLimit,
  isLiteAppPath,
  isLitePhoneWidth,
  LITE_BOARD_PHONE_COLUMN_LIMIT,
  LITE_PHONE_BREAKPOINT,
  LITE_PHONE_MEDIA_QUERY,
  LITE_TOUCH_BUTTONS_CLASS,
  LITE_TOUCH_CLASS,
  LITE_TOUCH_FIELD_CLASS,
  LITE_TOUCH_SQUARE_BUTTONS_CLASS,
  LITE_TOUCH_SQUARE_CLASS,
  LITE_TOUCH_TARGET_PX,
  limitLiteColumnIssues,
  shouldShowSidebarToggle,
} from "@/helpers/lite-mobile";

/** Pixels of Tailwind's `min-h-N` / `min-w-N` (N x 4px) in a class string, for the given prefix */
const pixelsOf = (classes: string, utility: "min-h" | "min-w"): number | undefined => {
  const match = new RegExp(`max-md:${utility}-(\\d+)(?:\\s|$)`).exec(classes);
  return match ? Number(match[1]) * 4 : undefined;
};

describe("phone width", () => {
  it("is narrower than 768px, as the shell's sidebar collapse is", () => {
    expect(LITE_PHONE_BREAKPOINT).toBe(768);
    expect(isLitePhoneWidth(360)).toBe(true);
    expect(isLitePhoneWidth(390)).toBe(true);
    expect(isLitePhoneWidth(767)).toBe(true);
    expect(isLitePhoneWidth(768)).toBe(false);
    expect(isLitePhoneWidth(1280)).toBe(false);
  });

  it("has a media query that agrees with it", () => {
    expect(LITE_PHONE_MEDIA_QUERY).toBe("(max-width: 767px)");
  });
});

describe("touch targets", () => {
  it("are at least 44px high on a phone", () => {
    expect(pixelsOf(LITE_TOUCH_CLASS, "min-h")).toBeGreaterThanOrEqual(LITE_TOUCH_TARGET_PX);
    expect(pixelsOf(LITE_TOUCH_SQUARE_CLASS, "min-h")).toBeGreaterThanOrEqual(LITE_TOUCH_TARGET_PX);
    expect(pixelsOf(LITE_TOUCH_SQUARE_CLASS, "min-w")).toBeGreaterThanOrEqual(LITE_TOUCH_TARGET_PX);
    expect(pixelsOf(LITE_TOUCH_FIELD_CLASS, "min-h")).toBeGreaterThanOrEqual(LITE_TOUCH_TARGET_PX);
  });

  it("reach the buttons of a wrapper, which propel's buttons need since they take no className", () => {
    expect(LITE_TOUCH_BUTTONS_CLASS).toBe("max-md:[&_button]:min-h-11");
    expect(LITE_TOUCH_SQUARE_BUTTONS_CLASS).toContain("max-md:[&_button]:min-w-11");
  });

  it("keep fields at 16px text so iOS does not zoom in on focus", () => {
    expect(LITE_TOUCH_FIELD_CLASS).toContain("max-md:text-16");
  });

  it("only apply on a phone, never to the desktop layout", () => {
    for (const classes of [
      LITE_TOUCH_CLASS,
      LITE_TOUCH_SQUARE_CLASS,
      LITE_TOUCH_FIELD_CLASS,
      LITE_TOUCH_BUTTONS_CLASS,
      LITE_TOUCH_SQUARE_BUTTONS_CLASS,
    ]) {
      for (const name of classes.split(" ")) expect(name.startsWith("max-md:")).toBe(true);
    }
  });
});

describe("board column limit", () => {
  const cards = Array.from({ length: 20 }, (_, index) => index);

  it("is unbounded on a larger screen and bounded on a phone", () => {
    expect(getLiteBoardColumnLimit(false)).toBe(Number.POSITIVE_INFINITY);
    expect(getLiteBoardColumnLimit(true)).toBe(LITE_BOARD_PHONE_COLUMN_LIMIT);
  });

  it("shows every card of a column on a larger screen", () => {
    const { shown, hiddenCount } = limitLiteColumnIssues(cards, getLiteBoardColumnLimit(false), false);
    expect(shown).toHaveLength(20);
    expect(hiddenCount).toBe(0);
  });

  it("holds the rest behind show more on a phone, in order", () => {
    const { shown, hiddenCount } = limitLiteColumnIssues(cards, LITE_BOARD_PHONE_COLUMN_LIMIT, false);
    expect(shown).toEqual(cards.slice(0, LITE_BOARD_PHONE_COLUMN_LIMIT));
    expect(hiddenCount).toBe(20 - LITE_BOARD_PHONE_COLUMN_LIMIT);
  });

  it("shows everything once expanded", () => {
    const { shown, hiddenCount } = limitLiteColumnIssues(cards, LITE_BOARD_PHONE_COLUMN_LIMIT, true);
    expect(shown).toHaveLength(20);
    expect(hiddenCount).toBe(0);
  });

  it("offers no show more for a column that fits, or one card over the limit is still hidden", () => {
    const fits = cards.slice(0, LITE_BOARD_PHONE_COLUMN_LIMIT);
    expect(limitLiteColumnIssues(fits, LITE_BOARD_PHONE_COLUMN_LIMIT, false).hiddenCount).toBe(0);
    const oneOver = cards.slice(0, LITE_BOARD_PHONE_COLUMN_LIMIT + 1);
    expect(limitLiteColumnIssues(oneOver, LITE_BOARD_PHONE_COLUMN_LIMIT, false).hiddenCount).toBe(1);
    expect(limitLiteColumnIssues([], LITE_BOARD_PHONE_COLUMN_LIMIT, false).shown).toEqual([]);
  });
});

describe("sidebar button", () => {
  it("recognises the Lite app's addresses", () => {
    expect(isLiteAppPath("/acme/my-tasks", "acme")).toBe(true);
    expect(isLiteAppPath("/acme/my-tasks/", "acme")).toBe(true);
    expect(isLiteAppPath("/acme/my-tasks/board/", "acme")).toBe(true);
    expect(isLiteAppPath("/acme/my-tasks/ABC-12/", "acme")).toBe(true);
    expect(isLiteAppPath("/acme/browse/ABC-12/", "acme")).toBe(false);
    expect(isLiteAppPath("/acme/my-tasks-old/", "acme")).toBe(false);
    expect(isLiteAppPath("/other/my-tasks/", "acme")).toBe(false);
    expect(isLiteAppPath("/acme/my-tasks/", undefined)).toBe(false);
  });

  it("shows on a Lite work item, where the Projects rule would hide it", () => {
    const base = { isAccordionNavigation: false, projectId: undefined, workItem: "ABC-12" };
    expect(shouldShowSidebarToggle({ ...base, isLiteApp: false })).toBe(false);
    expect(shouldShowSidebarToggle({ ...base, isLiteApp: true })).toBe(true);
  });

  it("keeps the Projects app's rule", () => {
    const base = { isAccordionNavigation: false, isLiteApp: false };
    expect(shouldShowSidebarToggle({ ...base, projectId: undefined, workItem: undefined })).toBe(true);
    expect(shouldShowSidebarToggle({ ...base, projectId: "p1", workItem: undefined })).toBe(false);
    expect(shouldShowSidebarToggle({ ...base, projectId: "p1", workItem: "ABC-1" })).toBe(false);
    expect(shouldShowSidebarToggle({ ...base, isAccordionNavigation: true, projectId: "p1", workItem: "x" })).toBe(
      true
    );
  });
});

describe("Lite components", () => {
  const root = join(__dirname, "..", "..", "components", "lite");
  const files = (dir: string): string[] =>
    readdirSync(dir).flatMap((name) => {
      const path = join(dir, name);
      return statSync(path).isDirectory() ? files(path) : path.endsWith(".tsx") ? [path] : [];
    });

  it("set no fixed width of 320px or more, which a 360px screen cannot hold with its padding", () => {
    for (const file of files(root)) {
      const source = readFileSync(file, "utf8");
      for (const match of source.matchAll(/(?<![:\w-])(?:min-)?w-\[(\d+)px\]/g)) {
        expect(Number(match[1]), `${file}: ${match[0]}`).toBeLessThan(320);
      }
    }
  });
});
