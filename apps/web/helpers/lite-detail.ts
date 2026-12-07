/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { IState, TLiteApproval, TLiteApprovalStep, TStateGroups } from "@plane/types";
import { getLiteBoardTargetStateId } from "@/helpers/lite-board";

/** The longest comment of a request for corrections the API takes */
export const LITE_CORRECTION_COMMENT_MAX = 2000;

/** `ABC-12` of a work item address, split; undefined when it is not one */
export function parseLiteWorkItemKey(key: string | undefined): { identifier: string; sequenceId: string } | undefined {
  const match = /^(.+)-(\d+)$/.exec(key ?? "");
  return match ? { identifier: match[1], sequenceId: match[2] } : undefined;
}

/** The address of a work item in Lite; it can be shared and opened from an email */
export const getLiteWorkItemPath = (workspaceSlug: string, identifier: string, sequenceId: string | number): string =>
  `/${workspaceSlug}/my-tasks/${identifier}-${sequenceId}/`;

/** The same work item in the Projects app, for everything Lite does not show */
export const getProjectsWorkItemPath = (
  workspaceSlug: string,
  identifier: string,
  sequenceId: string | number
): string => `/${workspaceSlug}/browse/${identifier}-${sequenceId}/`;

/** Done sub-items out of all, cancelled ones left out of both */
export function getLiteChecklistProgress(groups: readonly (TStateGroups | undefined)[]): {
  done: number;
  total: number;
} {
  const open = groups.filter((group) => group !== "cancelled");
  return { done: open.filter((group) => group === "completed").length, total: open.length };
}

/**
 * The state a ticked box gives a sub-item (the project's default state of the board's Done column) or an unticked
 * one (that of To do). Undefined when its project has no state for it.
 */
export const getLiteChecklistStateId = (projectStates: readonly IState[] | undefined, ticked: boolean) =>
  getLiteBoardTargetStateId(projectStates, ticked ? "done" : "todo");

export type TLiteReviewDecision = {
  step: TLiteApprovalStep;
  /** The acceptance's work item */
  acceptanceIssueId: string;
  isApprover: boolean;
  /** The step can be approved by the person now */
  canApprove: boolean;
  canRequestCorrections: boolean;
};

/**
 * What the person may do on a review work item: it is the step of `approval` whose work item is `reviewIssueId`.
 * Only the step's approver decides; the API checks the same rules again.
 */
export function getLiteReviewDecision(
  approval: TLiteApproval | undefined,
  reviewIssueId: string,
  userId: string | undefined
): TLiteReviewDecision | undefined {
  const step = approval?.steps.find((item) => item.issue_id === reviewIssueId);
  if (!approval || !step) return undefined;
  const isApprover = !!userId && step.approver_id === userId;
  return {
    step,
    acceptanceIssueId: approval.issue_id,
    isApprover,
    canApprove: isApprover && step.status === "available" && approval.my_available_step_ids.includes(step.id),
    canRequestCorrections: isApprover && approval.can_request_corrections,
  };
}

/** Why a comment of a request for corrections is not accepted, if it is not */
export function validateLiteCorrectionComment(comment: string): "required" | "too_long" | undefined {
  const trimmed = comment.trim();
  if (!trimmed) return "required";
  return trimmed.length > LITE_CORRECTION_COMMENT_MAX ? "too_long" : undefined;
}
