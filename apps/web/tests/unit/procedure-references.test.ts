/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { describe, expect, it } from "vitest";
import { WORK_ITEM_FILTER_PROPERTY_KEYS } from "@plane/types";
import type { TWorkItemFilterProperty } from "@plane/types";
import {
  getProcedureBadgeVersion,
  getProcedureReferenceFilterConfig,
  getProcedureReferenceValues,
  getSafeProcedureUrl,
  isValidProcedureUrl,
} from "@plane/utils";

describe("isValidProcedureUrl", () => {
  it("accepts an empty value and http(s) addresses", () => {
    expect(isValidProcedureUrl("")).toBe(true);
    expect(isValidProcedureUrl(null)).toBe(true);
    expect(isValidProcedureUrl("   ")).toBe(true);
    expect(isValidProcedureUrl("https://intranet.example/procedures/8.pdf")).toBe(true);
    expect(isValidProcedureUrl(" http://docs.example ")).toBe(true);
  });

  it("refuses other schemes and text that is not an address", () => {
    expect(isValidProcedureUrl("javascript:alert(1)")).toBe(false);
    expect(isValidProcedureUrl("file:///c:/procedure.pdf")).toBe(false);
    expect(isValidProcedureUrl("ftp://docs.example/p.pdf")).toBe(false);
    expect(isValidProcedureUrl("procedure 8")).toBe(false);
  });
});

describe("getSafeProcedureUrl", () => {
  it("returns the trimmed link only when it can be opened", () => {
    expect(getSafeProcedureUrl(" https://docs.example/p ")).toBe("https://docs.example/p");
    expect(getSafeProcedureUrl("javascript:alert(1)")).toBeNull();
    expect(getSafeProcedureUrl("")).toBeNull();
    expect(getSafeProcedureUrl(undefined)).toBeNull();
  });
});

describe("getProcedureBadgeVersion", () => {
  it("returns the trimmed version or null", () => {
    expect(getProcedureBadgeVersion(" 8 ")).toBe("8");
    expect(getProcedureBadgeVersion("")).toBeNull();
    expect(getProcedureBadgeVersion(null)).toBeNull();
  });
});

describe("getProcedureReferenceValues", () => {
  it("lists the distinct values of a key in natural order", () => {
    const references = {
      a: { procedure_ref: "4.2.10", form_ref: "F-2" },
      b: { procedure_ref: "4.2.9", form_ref: "F-10" },
      c: { procedure_ref: "4.2.9", form_ref: " " },
      d: { procedure_ref: null, form_ref: "F-2" },
    };
    expect(getProcedureReferenceValues(references, "procedure_ref")).toEqual(["4.2.9", "4.2.10"]);
    expect(getProcedureReferenceValues(references, "form_ref")).toEqual(["F-2", "F-10"]);
  });

  it("returns nothing for a project without references", () => {
    expect(getProcedureReferenceValues(undefined, "form_ref")).toEqual([]);
  });
});

describe("procedure reference filters", () => {
  it("are work item filter keys", () => {
    expect(WORK_ITEM_FILTER_PROPERTY_KEYS).toContain("procedure_ref");
    expect(WORK_ITEM_FILTER_PROPERTY_KEYS).toContain("form_ref");
  });

  it("offer the given values and use the label fallback", () => {
    const config = getProcedureReferenceFilterConfig<TWorkItemFilterProperty>("form_ref")({
      isEnabled: true,
      values: ["F-1", "F-2"],
      allowedOperators: new Set(["exact", "in"]),
      allowNegative: false,
    });
    expect(config.id).toBe("form_ref");
    expect(config.label).toBe("Form");
    expect(config.isEnabled).toBe(true);
    const operator = config.supportedOperatorConfigsMap.get("in") as { getOptions?: unknown } | undefined;
    const options = typeof operator?.getOptions === "function" ? operator.getOptions() : operator?.getOptions;
    expect((options as { value: string }[]).map((option) => option.value)).toEqual(["F-1", "F-2"]);
  });
});
