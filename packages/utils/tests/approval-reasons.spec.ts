/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { describe, expect, it } from "vitest";
import type { TApprovalCorrectionItem, TApprovalCorrectionRequest } from "@plane/types";
import {
  MAX_ANSWER_LENGTH,
  areDraftsReady,
  buildAnswerDrafts,
  countUnansweredItems,
  draftsToPayload,
  getRequestToAnswer,
  isDraftValid,
} from "../src/approval";

const item = (extra: Partial<TApprovalCorrectionItem> = {}): TApprovalCorrectionItem => ({
  annotation_id: null,
  kind: "reason",
  page: null,
  body: "Fix the barcode",
  author: "anna",
  resolved: false,
  answer: null,
  ...extra,
});

const request = (items: TApprovalCorrectionItem[], id = "r1"): TApprovalCorrectionRequest => ({
  id,
  version: 1,
  requested_by: "anna",
  comment: "Fix the barcode",
  created_at: "2027-01-01T10:00:00Z",
  items,
  answered_count: items.filter((entry) => entry.answer).length,
});

const answer = (outcome: "fixed" | "explained", text = "") => ({
  outcome,
  text,
  answered_by: "owner",
  answered_at: "2027-01-02T10:00:00Z",
});

describe("buildAnswerDrafts", () => {
  it("makes a draft for each item, with the answer already given", () => {
    const drafts = buildAnswerDrafts(
      request([item(), item({ annotation_id: "m1", kind: "remark", answer: answer("explained", "Die line") })])
    );
    expect(drafts).toEqual([
      { key: "reason", annotationId: null, outcome: null, text: "" },
      { key: "m1", annotationId: "m1", outcome: "explained", text: "Die line" },
    ]);
  });
});

describe("answers ready to send", () => {
  const draft = (outcome: "fixed" | "explained" | null, text = "") => ({
    key: "reason",
    annotationId: null,
    outcome,
    text,
  });

  it("needs a text for an explanation, not for a fix", () => {
    expect(isDraftValid(draft("fixed"))).toBe(true);
    expect(isDraftValid(draft("explained", "  "))).toBe(false);
    expect(isDraftValid(draft("explained", "Die line"))).toBe(true);
    expect(isDraftValid(draft(null))).toBe(true);
  });

  it("has a limit on the text", () => {
    expect(isDraftValid(draft("fixed", "x".repeat(MAX_ANSWER_LENGTH)))).toBe(true);
    expect(isDraftValid(draft("fixed", "x".repeat(MAX_ANSWER_LENGTH + 1)))).toBe(false);
  });

  it("needs at least one answer and no wrong one", () => {
    expect(areDraftsReady([draft(null)])).toBe(false);
    expect(areDraftsReady([draft("fixed"), draft(null)])).toBe(true);
    expect(areDraftsReady([draft("fixed"), draft("explained")])).toBe(false);
  });

  it("sends only the items that have an outcome, the remark by its ID", () => {
    expect(
      draftsToPayload([
        draft("fixed", " Done "),
        { key: "m1", annotationId: "m1", outcome: "explained", text: "Die line" },
        { key: "m2", annotationId: "m2", outcome: null, text: "ignored" },
      ])
    ).toEqual([
      { outcome: "fixed", text: "Done" },
      { annotation_id: "m1", outcome: "explained", text: "Die line" },
    ]);
  });
});

describe("the requests of the version before", () => {
  const previous = {
    version: 1,
    requests: [request([item(), item({ annotation_id: "m1", kind: "remark" })], "r1"), request([item()], "r2")],
  };

  it("counts the items nobody answered", () => {
    expect(countUnansweredItems(previous)).toBe(3);
    expect(countUnansweredItems(null)).toBe(0);
    expect(countUnansweredItems({ version: 1, requests: [request([item({ answer: answer("fixed") })])] })).toBe(0);
  });

  it("answers the newest request", () => {
    expect(getRequestToAnswer(previous)?.id).toBe("r2");
    expect(getRequestToAnswer(null)).toBeUndefined();
  });
});
