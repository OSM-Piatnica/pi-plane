/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { describe, expect, it } from "vitest";
import { getApprovalErrorMessage } from "../../helpers/approval-error";

const entries: Record<string, string> = {
  "approval.errors.cycle": "The unlock conditions form a cycle.",
  "approval.errors.comment_required": "Describe the corrections.",
  "approval.errors.other_department": "Only someone in the same department.",
  "issue.edit_restricted": "Only assignees may change this.",
};
// a translation store that echoes an unknown key back, like the real one
const t = (key: string) => entries[key] ?? key;

describe("getApprovalErrorMessage", () => {
  it("says a known code in the person's language", () => {
    expect(getApprovalErrorMessage({ error: "English", error_code: "cycle" }, "fallback", t)).toBe(
      "The unlock conditions form a cycle."
    );
  });

  it("says the refusals of a delegation in the person's language", () => {
    expect(getApprovalErrorMessage({ error: "English", error_code: "other_department" }, "fallback", t)).toBe(
      "Only someone in the same department."
    );
  });

  it("uses the sentence of the work item edit rule for a restricted project", () => {
    expect(getApprovalErrorMessage({ error_code: "work_item_edit_restricted" }, "fallback", t)).toBe(
      "Only assignees may change this."
    );
  });

  it("falls back to the server's sentence when the translation is missing or the code is unknown", () => {
    expect(getApprovalErrorMessage({ error: "English", error_code: "no_version" }, "fallback", t)).toBe("English");
    expect(getApprovalErrorMessage({ error: "Something new", error_code: "brand_new" }, "fallback", t)).toBe(
      "Something new"
    );
  });

  it("falls back to the given sentence when there is nothing else", () => {
    expect(getApprovalErrorMessage(undefined, "fallback", t)).toBe("fallback");
    expect(getApprovalErrorMessage({}, "fallback", t)).toBe("fallback");
    expect(getApprovalErrorMessage("plain text", "fallback", t)).toBe("plain text");
  });
});
