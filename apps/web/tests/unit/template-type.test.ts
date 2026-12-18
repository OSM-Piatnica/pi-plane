/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { describe, expect, it } from "vitest";
import { resolveTemplateTypeId } from "@/helpers/template-type";

describe("resolveTemplateTypeId", () => {
  it("keeps the chosen type when the template has none", () => {
    expect(resolveTemplateTypeId(undefined, "type-a")).toBe("type-a");
    expect(resolveTemplateTypeId(null, "type-a")).toBe("type-a");
  });
  it("uses the type of the template when it has one", () => {
    expect(resolveTemplateTypeId("type-b", "type-a")).toBe("type-b");
  });
  it("is null when there is no type at all", () => {
    expect(resolveTemplateTypeId(undefined, null)).toBeNull();
  });
});
