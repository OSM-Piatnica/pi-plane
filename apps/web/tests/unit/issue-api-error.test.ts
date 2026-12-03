/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { describe, expect, it } from "vitest";
import { getIssueApiErrorMessage } from "../../helpers/issue-api-error";

// a translation store that holds only these entries and echoes any other key back, like the real one
const entries: Record<string, string> = {
  "issue.edit_restricted": "Only assignees may change this.",
  "work_item_types.system_managed.change_refused": "The system manages this type.",
  "work_item_types.system_managed.state_refused": "The acceptance moves the state of this work item.",
  "work_item_types.system_managed.review_refused": "A review is made as a step of an acceptance.",
  "issue.relation.conflict.self": "{issue} cannot be related to itself.",
  "issue.relation.conflict.date.blocked_by": "{issue} cannot start until {related} is finished.",
  "issue.relation.conflict.lag_suffix": " Relation lag: {lag} d.",
};
const t = (key: string, params?: Record<string, unknown>) =>
  (entries[key] ?? key).replace(/\{(\w+)\}/g, (_, name: string) => String(params?.[name] ?? ""));

describe("getIssueApiErrorMessage", () => {
  it("says in the user's language that the project restricts changes to assignees", () => {
    const error = { error: "English text", error_code: "work_item_edit_restricted" };
    expect(getIssueApiErrorMessage(error, "fallback", t)).toBe("Only assignees may change this.");
  });

  it("falls back to the server's sentence when the translation is missing", () => {
    const error = { error: "English text", error_code: "work_item_edit_restricted" };
    expect(getIssueApiErrorMessage(error, "fallback", (key) => key)).toBe("English text");
  });

  it("explains a relation with itself", () => {
    const error = { error_code: "relation_self", issue_ref: "PRJ-1", related_ref: "PRJ-1" };
    expect(getIssueApiErrorMessage(error, "fallback", t)).toBe("PRJ-1 cannot be related to itself.");
  });

  it("mentions the lag of a relation that refused a date", () => {
    const error = {
      error_code: "relation_date_conflict",
      relation_type: "blocked_by",
      issue_ref: "PRJ-2",
      related_ref: "PRJ-1",
      lag_days: 3,
    };
    expect(getIssueApiErrorMessage(error, "fallback", t)).toBe(
      "PRJ-2 cannot start until PRJ-1 is finished. Relation lag: 3 d."
    );
  });

  it("leaves out the lag when there is none", () => {
    const error = {
      error_code: "relation_date_conflict",
      relation_type: "blocked_by",
      issue_ref: "A",
      related_ref: "B",
      lag_days: 0,
    };
    expect(getIssueApiErrorMessage(error, "fallback", t)).toBe("A cannot start until B is finished.");
  });

  it("says in the user's language that a system-managed type cannot be switched", () => {
    const error = { error: "English text", error_code: "WORK_ITEM_TYPE_SYSTEM_MANAGED" };
    expect(getIssueApiErrorMessage(error, "fallback", t)).toBe("The system manages this type.");
    // without a translation the server's sentence is shown, never the bare fallback
    expect(getIssueApiErrorMessage(error, "fallback", (key) => key)).toBe("English text");
    expect(getIssueApiErrorMessage(error, "fallback")).toBe("English text");
  });

  it("says in the user's language that the acceptance owns the state of its work items", () => {
    const state = { error: "English text", error_code: "WORK_ITEM_STATE_SYSTEM_MANAGED" };
    expect(getIssueApiErrorMessage(state, "fallback", t)).toBe("The acceptance moves the state of this work item.");
    expect(getIssueApiErrorMessage(state, "fallback", (key) => key)).toBe("English text");
    const review = { error: "English text", error_code: "WORK_ITEM_REVIEW_CREATED_BY_WORKFLOW" };
    expect(getIssueApiErrorMessage(review, "fallback", t)).toBe("A review is made as a step of an acceptance.");
  });

  it("reads codes that a serializer wrapped in a list", () => {
    const error = { error_code: ["relation_self"], issue_ref: ["PRJ-1"], related_ref: ["PRJ-1"] };
    expect(getIssueApiErrorMessage(error, "fallback", t)).toBe("PRJ-1 cannot be related to itself.");
  });
});
