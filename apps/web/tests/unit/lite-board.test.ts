/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { describe, expect, it, vi } from "vitest";
import type { IState, TLiteBoardIssue, TStateGroups } from "@plane/types";
import { getLiteErrorMessage } from "@/helpers/lite";
import {
  buildLiteCalendarStrip,
  getLiteBoardColumnKey,
  getLiteBoardDoneSince,
  getLiteBoardTargetStateId,
  groupLiteBoardIssues,
} from "@/helpers/lite-board";
import { LiteStore } from "@/store/lite.store";

// the store is always given fake services here; the real ones would need the API configuration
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

const state = (id: string, group: TStateGroups, sequence: number, isDefault = false): IState =>
  ({ id, group, sequence, default: isDefault, project_id: "p1", name: id, color: "", order: 0 }) as IState;

const issue = (id: string, overrides: Partial<TLiteBoardIssue> = {}): TLiteBoardIssue => ({
  id,
  name: `Item ${id}`,
  sequence_id: 1,
  project_id: "p1",
  state_id: "todo",
  state__group: "unstarted",
  priority: "none",
  start_date: null,
  finish_date: null,
  target_date: null,
  completed_at: null,
  assignee_ids: ["u1"],
  ...overrides,
});

describe("columns", () => {
  it("puts backlog and unstarted under To do, started under In progress, completed under Done, cancelled nowhere", () => {
    expect(getLiteBoardColumnKey("backlog")).toBe("todo");
    expect(getLiteBoardColumnKey("unstarted")).toBe("todo");
    expect(getLiteBoardColumnKey("started")).toBe("in_progress");
    expect(getLiteBoardColumnKey("completed")).toBe("done");
    expect(getLiteBoardColumnKey("cancelled")).toBeUndefined();
    expect(getLiteBoardColumnKey(null)).toBeUndefined();
  });

  it("orders open work items by due date then start, and done ones by latest completion", () => {
    const columns = groupLiteBoardIssues([
      issue("a", { target_date: null }),
      issue("b", { target_date: "2026-12-03" }),
      issue("c", { target_date: "2026-12-01" }),
      issue("x", { state__group: "cancelled" }),
      issue("d1", { state__group: "completed", completed_at: "2026-11-20T10:00:00Z" }),
      issue("d2", { state__group: "completed", completed_at: "2026-11-28T10:00:00Z" }),
      issue("s", { state__group: "started" }),
    ]);
    expect(columns.todo.map((item) => item.id)).toEqual(["c", "b", "a"]);
    expect(columns.in_progress.map((item) => item.id)).toEqual(["s"]);
    expect(columns.done.map((item) => item.id)).toEqual(["d2", "d1"]);
  });
});

describe("getLiteBoardTargetStateId", () => {
  const states = [
    state("backlog", "backlog", 1),
    state("todo", "unstarted", 2, true),
    state("later", "unstarted", 1),
    state("review", "started", 5),
    state("doing", "started", 3),
    state("done", "completed", 1),
    state("cancelled", "cancelled", 1),
  ];

  it("uses the project's default state when it lies in the column", () => {
    expect(getLiteBoardTargetStateId(states, "todo")).toBe("todo");
  });

  it("otherwise takes the first state of the column's group by order", () => {
    expect(getLiteBoardTargetStateId(states, "in_progress")).toBe("doing");
    expect(getLiteBoardTargetStateId(states, "done")).toBe("done");
  });

  it("falls back to backlog for To do, and gives nothing when the project has no state for the column", () => {
    expect(getLiteBoardTargetStateId([state("b", "backlog", 1), state("d", "completed", 1)], "todo")).toBe("b");
    expect(getLiteBoardTargetStateId([state("b", "backlog", 1)], "in_progress")).toBeUndefined();
    expect(getLiteBoardTargetStateId(undefined, "done")).toBeUndefined();
  });
});

describe("buildLiteCalendarStrip", () => {
  it("covers two weeks from the start of the week with the open work items due each day", () => {
    const days = buildLiteCalendarStrip(
      "2026-11-26",
      [
        issue("a", { target_date: "2026-11-26" }),
        issue("b", { target_date: "2026-12-06" }),
        issue("done", { target_date: "2026-11-26", state__group: "completed" }),
      ],
      1
    );
    expect(days).toHaveLength(14);
    expect(days[0].date).toBe("2026-11-23");
    expect(days[13].date).toBe("2026-12-06");
    expect(days.find((day) => day.isToday)?.issues.map((item) => item.id)).toEqual(["a"]);
    expect(days[13].issues.map((item) => item.id)).toEqual(["b"]);
    expect(days[5].isWeekend).toBe(true);
    expect(days[0].isWeekend).toBe(false);
  });

  it("starts on Sunday when the week does", () => {
    expect(buildLiteCalendarStrip("2026-11-26", [], 0)[0].date).toBe("2026-11-22");
  });

  it("looks back two weeks for the Done column", () => {
    expect(getLiteBoardDoneSince("2026-11-29")).toBe("2026-11-15");
  });
});

describe("getLiteErrorMessage", () => {
  it("reads the API's error text, else a field error, else the fallback", () => {
    expect(getLiteErrorMessage({ error: "Not allowed" }, "x")).toBe("Not allowed");
    expect(getLiteErrorMessage({ name: ["This field is required."] }, "x")).toBe("This field is required.");
    expect(getLiteErrorMessage(undefined, "x")).toBe("x");
  });
});

const fakeLiteApi = () => ({
  listBoardIssues: vi.fn().mockResolvedValue({ results: [], total_count: 0 }),
  createIssue: vi.fn().mockResolvedValue({ id: "new", sequence_id: 9, state_id: "todo" }),
  updateIssueState: vi.fn().mockResolvedValue(undefined),
  addBlockedBy: vi.fn().mockResolvedValue(undefined),
  getApproval: vi.fn(),
  approveStep: vi.fn(),
  requestCorrections: vi.fn(),
});
const focusApi = { getWorkspaceFocus: vi.fn() };

describe("LiteStore board", () => {
  it("asks for the person's open work items and those completed in the last two weeks", async () => {
    const api = fakeLiteApi();
    api.listBoardIssues
      .mockResolvedValueOnce({ results: [issue("a")], total_count: 400 })
      .mockResolvedValueOnce({ results: [issue("d", { state__group: "completed" })], total_count: 1 });
    const store = new LiteStore(focusApi, api);
    await store.fetchBoard("acme", "u1", "2026-11-29");
    expect(api.listBoardIssues).toHaveBeenCalledWith(
      "acme",
      expect.objectContaining({
        assignees: "u1",
        state_group: "backlog,unstarted,started",
      })
    );
    expect(api.listBoardIssues).toHaveBeenCalledWith(
      "acme",
      expect.objectContaining({
        assignees: "u1",
        state_group: "completed",
        completed_at: "2026-11-15;after",
      })
    );
    expect(store.boardColumns.todo.map((item) => item.id)).toEqual(["a"]);
    expect(store.boardColumns.done.map((item) => item.id)).toEqual(["d"]);
    expect(store.isBoardTruncated).toBe(true);
  });

  it("moves a work item at once and puts it back when the update fails", async () => {
    const api = fakeLiteApi();
    api.listBoardIssues.mockResolvedValueOnce({ results: [issue("a")], total_count: 1 });
    const store = new LiteStore(focusApi, api);
    await store.fetchBoard("acme", "u1", "2026-11-29");

    await store.moveBoardIssue("acme", "a", "doing", "started");
    expect(api.updateIssueState).toHaveBeenCalledWith("acme", "p1", "a", "doing");
    expect(store.boardColumns.in_progress.map((item) => item.id)).toEqual(["a"]);

    api.updateIssueState.mockRejectedValueOnce({ error: "no" });
    await expect(store.moveBoardIssue("acme", "a", "done", "completed")).rejects.toEqual({ error: "no" });
    expect(store.boardColumns.in_progress.map((item) => item.id)).toEqual(["a"]);
    expect(store.boardColumns.done).toEqual([]);
  });

  it("quick add creates a work item assigned to the person, with only a blocked-by relation to the task before", async () => {
    const api = fakeLiteApi();
    const store = new LiteStore(focusApi, api);
    const result = await store.quickAdd(
      "acme",
      "u1",
      { name: "  Print proofs ", project_id: "p2", target_date: "2026-12-04", after_issue_id: "prev" },
      "2026-11-29"
    );
    expect(api.createIssue).toHaveBeenCalledWith("acme", "p2", {
      name: "Print proofs",
      target_date: "2026-12-04",
      assignee_ids: ["u1"],
    });
    expect(api.addBlockedBy).toHaveBeenCalledWith("acme", "p2", "new", "prev");
    expect(api.listBoardIssues).toHaveBeenCalledTimes(2);
    expect(result).toEqual({ issueId: "new", relationFailed: false });
  });

  it("quick add without a task before adds no relation, and reports a relation that failed", async () => {
    const api = fakeLiteApi();
    const store = new LiteStore(focusApi, api);
    await store.quickAdd(
      "acme",
      "u1",
      { name: "A", project_id: "p1", target_date: null, after_issue_id: null },
      "2026-11-29"
    );
    expect(api.addBlockedBy).not.toHaveBeenCalled();

    api.addBlockedBy.mockRejectedValueOnce({ error: "cycle" });
    const result = await store.quickAdd(
      "acme",
      "u1",
      { name: "B", project_id: "p1", target_date: null, after_issue_id: "x" },
      "2026-11-29"
    );
    expect(result.relationFailed).toBe(true);
  });
});
