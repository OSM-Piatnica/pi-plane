/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { getApprovalEventParams } from "@plane/utils";

const localesDir = join(__dirname, "../../../../packages/i18n/src/locales");

describe("history line of an escalation (C8c)", () => {
  it("names the step from the payload of the event", () => {
    expect(
      getApprovalEventParams({
        version: 2,
        payload: { step_id: "s1", step_name: "Prawne", due_date: "2026-12-01", version: 2 },
      })
    ).toMatchObject({ number: 2, step: "Prawne" });
  });

  it("is written in every locale, with the step placed by the translation", () => {
    for (const locale of readdirSync(localesDir)) {
      const history = JSON.parse(readFileSync(join(localesDir, locale, "pi-extensions.json"), "utf8")).approval.history;
      expect(history.escalated, locale).toContain("{step}");
      // an event with no actor: the line must not ask for one
      expect(history.escalated, locale).not.toContain("{actor}");
    }
  });
});
