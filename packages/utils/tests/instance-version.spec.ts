/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { describe, expect, it } from "vitest";
import { formatInstanceVersion } from "../src/string";

describe("formatInstanceVersion", () => {
  it("restores the v that register_instance strips from a release tag", () => {
    expect(formatInstanceVersion("1.5.3")).toBe("v1.5.3");
  });

  it("keeps non-release tags as they are", () => {
    expect(formatInstanceVersion("latest")).toBe("latest");
    expect(formatInstanceVersion("preview")).toBe("preview");
  });
});
