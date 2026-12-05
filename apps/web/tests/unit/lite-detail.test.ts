/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { describe, expect, it, vi } from "vitest";
import type { IState, TLiteApproval, TStateGroups } from "@plane/types";
import {
  getLiteChecklistProgress,
  getLiteChecklistStateId,
  getLiteReviewDecision,
  getLiteWorkItemPath,
  getProjectsWorkItemPath,
  LITE_CORRECTION_COMMENT_MAX,
  parseLiteWorkItemKey,
  validateLiteCorrectionComment,
} from "@/helpers/lite-detail";
import { LiteStore } from "@/store/lite.store";

vi.mock("@/services/focus.service", () => ({
  FocusService: class {
    getWorkspaceFocus = vi.fn();
  },
}));
vi.mock("@/services/lite.service", () => ({
  LiteService: class {
    getApproval = vi.fn();
  },
}));

const state = (id: string, group: TStateGroups, sequence: number, isDefault = false): IState =>
  ({ id, group, sequence, default: isDefault, project_id: "p1", name: id, color: "", order: 0 }) as IState;

const approval = (overrides: Partial<TLiteApproval> = {}): TLiteApproval => ({
  id: "a1",
  issue_id: "acc",
  steps: [
    { id: "s1", issue_id: "rev1", name: "Quality", approver_id: "u1", status: "available", decision: null },
    { id: "s2", issue_id: "rev2", name: "Legal", approver_id: "u2", status: "locked", decision: null },
  ],
  my_available_step_ids: ["s1"],
  can_request_corrections: true,
  ...overrides,
});

describe("work item address", () => {
  it("splits a key at its last dash", () => {
    expect(parseLiteWorkItemKey("ABC-12")).toEqual({ identifier: "ABC", sequenceId: "12" });
    expect(parseLiteWorkItemKey("A-B-7")).toEqual({ identifier: "A-B", sequenceId: "7" });
    expect(parseLiteWorkItemKey("board")).toBeUndefined();
    expect(parseLiteWorkItemKey("ABC-x")).toBeUndefined();
    expect(parseLiteWorkItemKey(undefined)).toBeUndefined();
  });

  it("builds the Lite and the Projects address", () => {
    expect(getLiteWorkItemPath("ws", "ABC", 12)).toBe("/ws/my-tasks/ABC-12/");
    expect(getProjectsWorkItemPath("ws", "ABC", "12")).toBe("/ws/browse/ABC-12/");
  });
});

describe("checklist", () => {
  it("counts completed sub-items and leaves cancelled ones out", () => {
    expect(getLiteChecklistProgress(["completed", "started", "cancelled", undefined, "completed"])).toEqual({
      done: 2,
      total: 4,
    });
    expect(getLiteChecklistProgress([])).toEqual({ done: 0, total: 0 });
  });

  it("ticks to the Done column's state and unticks to the To do column's state", () => {
    const states = [
      state("b", "backlog", 1),
      state("u", "unstarted", 2, true),
      state("c1", "completed", 3),
      state("c2", "completed", 4),
    ];
    expect(getLiteChecklistStateId(states, true)).toBe("c1");
    expect(getLiteChecklistStateId(states, false)).toBe("u");
    expect(getLiteChecklistStateId([state("s", "started", 1)], true)).toBeUndefined();
  });
});

describe("review decision", () => {
  it("lets the approver of an available step approve and request corrections", () => {
    const decision = getLiteReviewDecision(approval(), "rev1", "u1");
    expect(decision).toMatchObject({ isApprover: true, canApprove: true, canRequestCorrections: true });
  });

  it("gives nothing to someone else, nor for a step that is not available", () => {
    expect(getLiteReviewDecision(approval(), "rev1", "u9")).toMatchObject({
      isApprover: false,
      canApprove: false,
      canRequestCorrections: false,
    });
    expect(getLiteReviewDecision(approval(), "rev2", "u2")).toMatchObject({ isApprover: true, canApprove: false });
  });

  it("follows the server's flag for corrections", () => {
    const decision = getLiteReviewDecision(approval({ can_request_corrections: false }), "rev1", "u1");
    expect(decision?.canRequestCorrections).toBe(false);
  });

  it("is undefined when the work item is no step", () => {
    expect(getLiteReviewDecision(approval(), "other", "u1")).toBeUndefined();
    expect(getLiteReviewDecision(undefined, "rev1", "u1")).toBeUndefined();
  });
});

describe("correction comment", () => {
  it("is required and limited", () => {
    expect(validateLiteCorrectionComment("  ")).toBe("required");
    expect(validateLiteCorrectionComment("Fix the label")).toBeUndefined();
    expect(validateLiteCorrectionComment("x".repeat(LITE_CORRECTION_COMMENT_MAX + 1))).toBe("too_long");
  });
});

describe("LiteStore approvals", () => {
  const make = () => {
    const api = {
      listBoardIssues: vi.fn(),
      createIssue: vi.fn(),
      updateIssueState: vi.fn(),
      addBlockedBy: vi.fn(),
      getApproval: vi.fn().mockResolvedValue(approval()),
      approveStep: vi.fn().mockResolvedValue(undefined),
      requestCorrections: vi.fn().mockResolvedValue(undefined),
    };
    return { api, store: new LiteStore({ getWorkspaceFocus: vi.fn() }, api) };
  };

  it("keeps the acceptance by its work item", async () => {
    const { store, api } = make();
    await store.fetchApproval("ws", "p1", "acc");
    expect(api.getApproval).toHaveBeenCalledWith("ws", "p1", "acc");
    expect(store.getApproval("acc")?.steps).toHaveLength(2);
    expect(store.getApproval("none")).toBeUndefined();
  });

  it("reloads the acceptance after a decision", async () => {
    const { store, api } = make();
    await store.approveStep("ws", "p1", "acc", "s1");
    expect(api.approveStep).toHaveBeenCalledWith("ws", "p1", "acc", "s1");
    await store.requestCorrections("ws", "p1", "acc", "  Fix it ");
    expect(api.requestCorrections).toHaveBeenCalledWith("ws", "p1", "acc", "Fix it");
    expect(api.getApproval).toHaveBeenCalledTimes(2);
  });

  it("rethrows a refused decision without reloading", async () => {
    const { store, api } = make();
    api.approveStep.mockRejectedValue({ error: "not_approver" });
    await expect(store.approveStep("ws", "p1", "acc", "s1")).rejects.toEqual({ error: "not_approver" });
    expect(api.getApproval).not.toHaveBeenCalled();
  });
});
