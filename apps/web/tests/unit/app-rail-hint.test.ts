/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { describe, expect, it } from "vitest";
import {
  dismissRailHint,
  getRailHintStorageKey,
  isRailHintDismissed,
  shouldShowAppRailHint,
} from "@/components/app-rail/rail-hint";

const memoryStorage = () => {
  const items = new Map<string, string>();
  return {
    getItem: (key: string) => items.get(key) ?? null,
    setItem: (key: string, value: string) => void items.set(key, value),
  };
};

const blockedStorage = {
  getItem: () => {
    throw new Error("blocked");
  },
  setItem: () => {
    throw new Error("blocked");
  },
};

const base = { userId: "u1", isRailVisible: true, appCount: 2, isDismissed: false };

describe("shouldShowAppRailHint", () => {
  it("shows to a person whose rail has two or more apps", () => {
    expect(shouldShowAppRailHint(base)).toBe(true);
    expect(shouldShowAppRailHint({ ...base, appCount: 3 })).toBe(true);
  });

  it("does not show with one app, an undocked rail, a dismissal or an unknown person", () => {
    expect(shouldShowAppRailHint({ ...base, appCount: 1 })).toBe(false);
    expect(shouldShowAppRailHint({ ...base, isRailVisible: false })).toBe(false);
    expect(shouldShowAppRailHint({ ...base, isDismissed: true })).toBe(false);
    expect(shouldShowAppRailHint({ ...base, userId: undefined })).toBe(false);
  });
});

describe("rail hint dismissal storage", () => {
  it("remembers a dismissal per person", () => {
    const storage = memoryStorage();
    expect(isRailHintDismissed("u1", storage)).toBe(false);
    expect(dismissRailHint("u1", storage)).toBe(true);
    expect(isRailHintDismissed("u1", storage)).toBe(true);
    expect(isRailHintDismissed("u2", storage)).toBe(false);
    expect(getRailHintStorageKey("u1")).not.toBe(getRailHintStorageKey("u2"));
  });

  it("reads as not dismissed and reports failure when storage is blocked or missing", () => {
    expect(isRailHintDismissed("u1", blockedStorage)).toBe(false);
    expect(dismissRailHint("u1", blockedStorage)).toBe(false);
    expect(dismissRailHint("u1", undefined)).toBe(false);
  });
});
