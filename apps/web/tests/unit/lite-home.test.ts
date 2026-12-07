/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { describe, expect, it, vi } from "vitest";
import type { TFocus, TFocusIssue } from "@plane/types";
import { buildLiteHomeSections, getFocusIssueKey, isAfterDay, isLiteHomeEmpty } from "@/helpers/lite";
import { LiteStore } from "@/store/lite.store";

// the store is always given a fake service here; the real one would need the API configuration
vi.mock("@/services/focus.service", () => ({
  FocusService: class {
    getWorkspaceFocus = vi.fn();
  },
}));
vi.mock("@/services/lite.service", () => ({
  LiteService: class {
    listBoardIssues = vi.fn();
  },
}));

const issue = (id: string, overrides: Partial<TFocusIssue> = {}): TFocusIssue => ({
  id,
  name: `Item ${id}`,
  sequence_id: 1,
  project_id: "p1",
  project_identifier: "ABC",
  state_id: "s1",
  state_group: "unstarted",
  priority: "none",
  start_date: null,
  finish_date: null,
  target_date: null,
  assignee_ids: [],
  group_assignee_ids: [],
  ...overrides,
});

const empty = { count: 0, items: [] };

const focus = (overrides: Partial<TFocus> = {}): TFocus => ({
  today: "2026-11-29",
  department_ids: [],
  raci_enabled: false,
  next: empty,
  blocked: empty,
  waiting_on_us: empty,
  to_approve: empty,
  overdue: empty,
  ...overrides,
});

const keys = (data: TFocus) => buildLiteHomeSections(data).map((section) => section.key);

describe("buildLiteHomeSections", () => {
  it("shows the sections in the order of the plan, without To approve while RACI is off and nothing waits", () => {
    expect(keys(focus())).toEqual(["now", "waiting_on_others", "waiting_on_me", "overdue"]);
    expect(keys(focus({ raci_enabled: true }))).toEqual([
      "now",
      "waiting_on_others",
      "waiting_on_me",
      "to_approve",
      "overdue",
    ]);
    // approval steps (C1) can fill the list while RACI is off; an extra field on the items is fine
    const toApprove = { count: 1, items: [{ ...issue("a"), approver_department_ids: [], approval_step: {} }] };
    expect(keys(focus({ to_approve: toApprove }))).toContain("to_approve");
  });

  it("puts only the startable work items under To do now and marks those that start later", () => {
    const sections = buildLiteHomeSections(
      focus({
        next: {
          count: 3,
          items: [
            { ...issue("a"), startable: true },
            { ...issue("b", { start_date: "2026-12-05" }), startable: true },
            { ...issue("c"), startable: false },
          ],
        },
      })
    );
    const now = sections[0];
    expect(now.rows.map((row) => row.issue.id)).toEqual(["a", "b"]);
    expect(now.rows.map((row) => row.startsLater)).toEqual([false, true]);
    expect(now.count).toBe(2);
    expect(now.isTruncated).toBe(false);
  });

  it("says To do now is cut off only when every row shown is startable and more match", () => {
    const startable = { ...issue("a"), startable: true };
    const cut = buildLiteHomeSections(focus({ next: { count: 5, items: [startable] } }))[0];
    expect(cut.isTruncated).toBe(true);
    const notCut = buildLiteHomeSections(
      focus({ next: { count: 5, items: [startable, { ...issue("b"), startable: false }] } })
    )[0];
    expect(notCut.isTruncated).toBe(false);
  });

  it("carries the links, the hidden ones and the overdue reasons", () => {
    const predecessor = issue("p", { assignee_ids: ["u2"] });
    const sections = buildLiteHomeSections(
      focus({
        blocked: {
          count: 3,
          items: [
            {
              ...issue("b"),
              blocked_by: [{ relation_type: "blocked_by", holds: "start", issue: predecessor }],
              hidden_blocked_by_count: 1,
            },
          ],
        },
        waiting_on_us: {
          count: 1,
          items: [
            {
              ...issue("w"),
              waiting_on: [{ relation_type: "start_after", holds: "start", issue: issue("mine") }],
              hidden_waiting_on_count: 0,
            },
          ],
        },
        overdue: { count: 1, items: [{ ...issue("o"), overdue: ["due", "finish"] }] },
      })
    );
    const byKey = Object.fromEntries(sections.map((section) => [section.key, section]));
    expect(byKey.waiting_on_others.rows[0].links[0].issue.id).toBe("p");
    expect(byKey.waiting_on_others.rows[0].hiddenLinkCount).toBe(1);
    expect(byKey.waiting_on_others.count).toBe(3);
    expect(byKey.waiting_on_others.isTruncated).toBe(true);
    expect(byKey.waiting_on_me.rows[0].links[0].issue.id).toBe("mine");
    expect(byKey.overdue.rows[0].overdue).toEqual(["due", "finish"]);
    expect(isLiteHomeEmpty(sections)).toBe(false);
  });

  it("is empty when no list has anything", () => {
    expect(isLiteHomeEmpty(buildLiteHomeSections(focus({ raci_enabled: true })))).toBe(true);
  });
});

describe("small helpers", () => {
  it("compares days and builds the work item key", () => {
    expect(isAfterDay("2026-12-01", "2026-11-29")).toBe(true);
    expect(isAfterDay("2026-11-29", "2026-11-29")).toBe(false);
    expect(isAfterDay(null, "2026-11-29")).toBe(false);
    expect(getFocusIssueKey({ project_identifier: "ABC", sequence_id: 12 })).toBe("ABC-12");
  });
});

describe("LiteStore", () => {
  it("loads the focus lists with the Lite limit and builds the sections", async () => {
    const getWorkspaceFocus = vi.fn().mockResolvedValue(focus());
    const store = new LiteStore({ getWorkspaceFocus });
    expect(store.homeSections).toEqual([]);
    await store.fetchFocus("acme");
    expect(getWorkspaceFocus).toHaveBeenCalledWith("acme", 100);
    expect(store.homeSections.map((section) => section.key)).toEqual(keys(focus()));
  });

  it("drops an answer for a workspace the user has left in the meantime", async () => {
    const pending: { resolve?: (value: TFocus) => void } = {};
    const getWorkspaceFocus = vi
      .fn()
      .mockImplementationOnce(() => new Promise<TFocus>((resolve) => (pending.resolve = resolve)))
      .mockResolvedValueOnce(focus({ today: "2026-12-01" }));
    const store = new LiteStore({ getWorkspaceFocus });
    const first = store.fetchFocus("acme");
    await store.fetchFocus("other");
    pending.resolve?.(focus({ today: "2026-11-01" }));
    await first;
    expect(store.workspaceSlug).toBe("other");
    expect(store.focus?.today).toBe("2026-12-01");
  });
});
