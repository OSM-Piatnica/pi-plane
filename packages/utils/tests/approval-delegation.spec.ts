/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { describe, expect, it } from "vitest";
import type { TApproverSuggestion } from "@plane/types";
import { canDelegateStep, getDelegationParties, getVisibleSuggestions, MAX_VISIBLE_SUGGESTIONS } from "../src/approval";

const person = (id: string, extra: Partial<TApproverSuggestion> = {}): TApproverSuggestion => ({
  id,
  name: id,
  department_id: "d1",
  department_order: 0,
  is_guest: false,
  already_approver: false,
  ...extra,
});

describe("getVisibleSuggestions", () => {
  it("keeps the server's order and leaves out the person already chosen", () => {
    expect(getVisibleSuggestions([person("a"), person("b"), person("c")], "b").map((item) => item.id)).toEqual([
      "a",
      "c",
    ]);
  });

  it("shows at most the limit", () => {
    const many = Array.from({ length: 10 }, (_, index) => person(`p${index}`));
    expect(getVisibleSuggestions(many, null)).toHaveLength(MAX_VISIBLE_SUGGESTIONS);
    expect(getVisibleSuggestions(many, null, 2)).toHaveLength(2);
  });

  it("copes with nothing to suggest", () => {
    expect(getVisibleSuggestions(undefined, "a")).toEqual([]);
    expect(getVisibleSuggestions([], undefined)).toEqual([]);
  });
});

describe("canDelegateStep", () => {
  it("offers a step the server lists, on the latest version only", () => {
    expect(canDelegateStep(["s1"], "s1", true)).toBe(true);
    expect(canDelegateStep(["s1"], "s2", true)).toBe(false);
    expect(canDelegateStep(["s1"], "s1", false)).toBe(false);
    expect(canDelegateStep(undefined, "s1", true)).toBe(false);
  });
});

describe("getDelegationParties", () => {
  it("reads the two approvers out of the payload", () => {
    expect(getDelegationParties({ payload: { from: "u1", to: "u2" } })).toEqual({ from: "u1", to: "u2" });
  });

  it("is empty for what is missing", () => {
    expect(getDelegationParties({ payload: {} })).toEqual({ from: "", to: "" });
    expect(getDelegationParties({ payload: { from: null, to: 3 } })).toEqual({ from: "", to: "" });
  });
});
