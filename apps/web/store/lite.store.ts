/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { action, computed, makeObservable, observable, runInAction } from "mobx";
import type {
  TFocus,
  TLiteApproval,
  TLiteBoardColumnKey,
  TLiteBoardIssue,
  TLiteQuickAddData,
  TStateGroups,
} from "@plane/types";
import { buildLiteHomeSections } from "@/helpers/lite";
import type { TLiteHomeSection } from "@/helpers/lite";
import { getLiteBoardDoneSince, groupLiteBoardIssues, LITE_BOARD_OPEN_GROUPS } from "@/helpers/lite-board";
import { FocusService } from "@/services/focus.service";
import { LiteService } from "@/services/lite.service";

type TFocusApi = Pick<FocusService, "getWorkspaceFocus">;
type TLiteApi = Pick<
  LiteService,
  | "listBoardIssues"
  | "createIssue"
  | "updateIssueState"
  | "addBlockedBy"
  | "getApproval"
  | "approveStep"
  | "requestCorrections"
>;

/** Work items per focus list on the Lite home; the API allows up to 200 */
export const LITE_FOCUS_LIMIT = 100;
/** Open work items on the board; the list allows up to 1000 */
export const LITE_BOARD_OPEN_LIMIT = 300;
/** Completed work items in the Done column */
export const LITE_BOARD_DONE_LIMIT = 50;

export type TLiteQuickAddResult = {
  issueId: string;
  /** The work item was created, but its "blocked by" relation could not be added */
  relationFailed: boolean;
};

export interface ILiteStore {
  /** The focus lists of `workspaceSlug`, once loaded */
  focus: TFocus | undefined;
  /** The workspace the data belongs to; another workspace starts empty */
  workspaceSlug: string | undefined;
  /** The sections of the Lite home, empty until the focus lists are loaded */
  homeSections: TLiteHomeSection[];
  /** The person's work items on the board, once loaded */
  boardIssues: TLiteBoardIssue[] | undefined;
  /** More open work items match than the board holds */
  isBoardTruncated: boolean;
  boardColumns: Record<TLiteBoardColumnKey, TLiteBoardIssue[]>;
  /** The acceptances of review work items opened in the detail, by the acceptance's work item id */
  approvals: Record<string, TLiteApproval>;
  getApproval: (approvalIssueId: string | null | undefined) => TLiteApproval | undefined;
  fetchApproval: (workspaceSlug: string, projectId: string, approvalIssueId: string) => Promise<TLiteApproval>;
  /** Approves a step, then reloads the acceptance (the error of a refused decision is rethrown) */
  approveStep: (workspaceSlug: string, projectId: string, approvalIssueId: string, stepId: string) => Promise<void>;
  /** Requests corrections with a comment, then reloads the acceptance */
  requestCorrections: (
    workspaceSlug: string,
    projectId: string,
    approvalIssueId: string,
    comment: string
  ) => Promise<void>;
  fetchFocus: (workspaceSlug: string) => Promise<TFocus>;
  fetchBoard: (workspaceSlug: string, userId: string, today: string) => Promise<void>;
  /** Moves a work item to another state at once, and back when the request fails (the error is rethrown) */
  moveBoardIssue: (workspaceSlug: string, issueId: string, stateId: string, stateGroup: TStateGroups) => Promise<void>;
  /** Creates a work item assigned to the person, with the "blocked by" relation of "after task", and reloads the board */
  quickAdd: (
    workspaceSlug: string,
    userId: string,
    data: TLiteQuickAddData,
    today: string
  ) => Promise<TLiteQuickAddResult>;
}

/** Data of the "My tasks" (Lite) app (`docs/lite.md`) */
export class LiteStore implements ILiteStore {
  focus: TFocus | undefined = undefined;
  workspaceSlug: string | undefined = undefined;
  boardIssues: TLiteBoardIssue[] | undefined = undefined;
  isBoardTruncated = false;
  approvals: Record<string, TLiteApproval> = {};
  private focusService: TFocusApi;
  private liteService: TLiteApi;

  constructor(focusService: TFocusApi = new FocusService(), liteService: TLiteApi = new LiteService()) {
    makeObservable<LiteStore, "focusService" | "liteService">(this, {
      focus: observable.ref,
      workspaceSlug: observable,
      boardIssues: observable.ref,
      isBoardTruncated: observable,
      approvals: observable.ref,
      fetchApproval: action,
      approveStep: action,
      requestCorrections: action,
      focusService: false,
      liteService: false,
      homeSections: computed,
      boardColumns: computed,
      fetchFocus: action,
      fetchBoard: action,
      moveBoardIssue: action,
      quickAdd: action,
    });
    this.focusService = focusService;
    this.liteService = liteService;
  }

  get homeSections(): TLiteHomeSection[] {
    return this.focus ? buildLiteHomeSections(this.focus) : [];
  }

  get boardColumns(): Record<TLiteBoardColumnKey, TLiteBoardIssue[]> {
    return groupLiteBoardIssues(this.boardIssues ?? []);
  }

  private selectWorkspace(workspaceSlug: string) {
    if (this.workspaceSlug === workspaceSlug) return;
    this.workspaceSlug = workspaceSlug;
    this.focus = undefined;
    this.boardIssues = undefined;
    this.isBoardTruncated = false;
    this.approvals = {};
  }

  getApproval = (approvalIssueId: string | null | undefined): TLiteApproval | undefined =>
    approvalIssueId ? this.approvals[approvalIssueId] : undefined;

  fetchApproval = async (workspaceSlug: string, projectId: string, approvalIssueId: string): Promise<TLiteApproval> => {
    this.selectWorkspace(workspaceSlug);
    const approval = await this.liteService.getApproval(workspaceSlug, projectId, approvalIssueId);
    runInAction(() => {
      if (this.workspaceSlug === workspaceSlug) this.approvals = { ...this.approvals, [approvalIssueId]: approval };
    });
    return approval;
  };

  approveStep = async (workspaceSlug: string, projectId: string, approvalIssueId: string, stepId: string) => {
    await this.liteService.approveStep(workspaceSlug, projectId, approvalIssueId, stepId);
    await this.fetchApproval(workspaceSlug, projectId, approvalIssueId);
  };

  requestCorrections = async (workspaceSlug: string, projectId: string, approvalIssueId: string, comment: string) => {
    await this.liteService.requestCorrections(workspaceSlug, projectId, approvalIssueId, comment.trim());
    await this.fetchApproval(workspaceSlug, projectId, approvalIssueId);
  };

  fetchFocus = async (workspaceSlug: string): Promise<TFocus> => {
    this.selectWorkspace(workspaceSlug);
    const focus = await this.focusService.getWorkspaceFocus(workspaceSlug, LITE_FOCUS_LIMIT);
    runInAction(() => {
      // an answer for a workspace the user has left in the meantime is dropped
      if (this.workspaceSlug === workspaceSlug) this.focus = focus;
    });
    return focus;
  };

  fetchBoard = async (workspaceSlug: string, userId: string, today: string): Promise<void> => {
    this.selectWorkspace(workspaceSlug);
    const [open, done] = await Promise.all([
      this.liteService.listBoardIssues(workspaceSlug, {
        assignees: userId,
        state_group: LITE_BOARD_OPEN_GROUPS.join(","),
        order_by: "target_date",
        per_page: LITE_BOARD_OPEN_LIMIT,
      }),
      this.liteService.listBoardIssues(workspaceSlug, {
        assignees: userId,
        state_group: "completed",
        completed_at: `${getLiteBoardDoneSince(today)};after`,
        order_by: "-completed_at",
        per_page: LITE_BOARD_DONE_LIMIT,
      }),
    ]);
    runInAction(() => {
      if (this.workspaceSlug !== workspaceSlug) return;
      this.boardIssues = [...(open?.results ?? []), ...(done?.results ?? [])];
      this.isBoardTruncated = (open?.total_count ?? 0) > (open?.results?.length ?? 0);
    });
  };

  moveBoardIssue = async (
    workspaceSlug: string,
    issueId: string,
    stateId: string,
    stateGroup: TStateGroups
  ): Promise<void> => {
    const before = this.boardIssues?.find((issue) => issue.id === issueId);
    if (!before || before.state_id === stateId) return;
    const replace = (next: TLiteBoardIssue) => {
      this.boardIssues = (this.boardIssues ?? []).map((issue) => (issue.id === issueId ? next : issue));
    };
    replace({
      ...before,
      state_id: stateId,
      state__group: stateGroup,
      completed_at: stateGroup === "completed" ? new Date().toISOString() : null,
    });
    try {
      await this.liteService.updateIssueState(workspaceSlug, before.project_id, issueId, stateId);
    } catch (error) {
      runInAction(() => replace(before));
      throw error;
    }
  };

  quickAdd = async (
    workspaceSlug: string,
    userId: string,
    data: TLiteQuickAddData,
    today: string
  ): Promise<TLiteQuickAddResult> => {
    const created = await this.liteService.createIssue(workspaceSlug, data.project_id, {
      name: data.name.trim(),
      target_date: data.target_date,
      assignee_ids: [userId],
    });
    let relationFailed = false;
    if (data.after_issue_id) {
      try {
        await this.liteService.addBlockedBy(workspaceSlug, data.project_id, created.id, data.after_issue_id);
      } catch {
        relationFailed = true;
      }
    }
    // the work item exists whatever happens to the reload; the board catches up on its next load
    await this.fetchBoard(workspaceSlug, userId, today).catch(() => undefined);
    return { issueId: created.id, relationFailed };
  };
}
