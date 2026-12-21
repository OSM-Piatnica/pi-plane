/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type {
  TApproval,
  TApprovalEvent,
  TApprovalDecision,
  TApprovalStep,
  TApprovalStepStatus,
  TApprovalUnlockMode,
  TApprovalVersionDetail,
  TApprovalVersionSummary,
} from "@plane/types";
import type { TWorkflowRuleStep } from "./workflow";
import { getPrerequisites } from "./workflow";

/** One row of the steps list: a step of the current workflow, or of an older version's own copy of it. */
export type TApprovalStepRow = {
  id: string;
  name: string;
  approverId: string | null;
  /** `YYYY-MM-DD` or null. */
  dueDate: string | null;
  mode: TApprovalUnlockMode;
  dependsOn: string[];
  restart: boolean;
  /** `incomplete` is a step that was never approved on an older version, which can no longer be approved. */
  status: TApprovalStepStatus | "incomplete";
  decision: TApprovalDecision | null;
  /** The work item (kind review) of the step; only the current workflow has them. */
  issueId: string | null;
};

export const rowsOfCurrentSteps = (steps: TApprovalStep[]): TApprovalStepRow[] =>
  steps.map((step) => ({
    id: step.id,
    name: step.name,
    approverId: step.approver_id,
    dueDate: step.due_date,
    mode: step.unlock_mode,
    dependsOn: step.depends_on,
    restart: step.restart_on_new_version,
    status: step.status,
    decision: step.decision,
    issueId: step.issue_id,
  }));

/**
 * The steps of an older version as it was: its own copy of the workflow with its own decisions, read-only. A step
 * without a decision is `incomplete`, since nothing can be approved on an older version any more.
 */
export const rowsOfVersion = (version: TApprovalVersionDetail): TApprovalStepRow[] => {
  const decisions = new Map(version.decisions.map((decision) => [decision.step_id, decision]));
  return version.workflow.map((step) => {
    const decision = decisions.get(step.id) ?? null;
    return {
      id: step.id,
      name: step.name,
      approverId: step.approver,
      dueDate: step.due,
      mode: step.mode,
      dependsOn: step.depends_on,
      restart: step.restart,
      status: decision ? "approved" : "incomplete",
      decision,
      issueId: null,
    };
  });
};

export const ruleStepOfRow = (row: TApprovalStepRow): TWorkflowRuleStep => ({
  id: row.id,
  mode: row.mode,
  dependsOn: row.dependsOn,
});

/** The names of the steps a row still waits for (its prerequisites that are not approved); "removed" ones are skipped. */
export const getMissingPrerequisites = (rows: TApprovalStepRow[], row: TApprovalStepRow): TApprovalStepRow[] => {
  const rules = rows.map(ruleStepOfRow);
  const approved = new Set(rows.filter((other) => other.status === "approved").map((other) => other.id));
  return getPrerequisites(rules, ruleStepOfRow(row))
    .filter((id) => !approved.has(id))
    .map((id) => rows.find((other) => other.id === id))
    .filter((other): other is TApprovalStepRow => !!other);
};

/** A step is late when it is not approved and its due date (`YYYY-MM-DD`) is before `today`. */
export const isStepOverdue = (row: Pick<TApprovalStepRow, "dueDate" | "status">, today: string): boolean =>
  !!row.dueDate && row.status !== "approved" && row.dueDate < today;

/** Today as `YYYY-MM-DD` in the local time zone. */
const pad = (value: number) => String(value).padStart(2, "0");

export const getTodayISO = (now: Date = new Date()): string => {
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
};

export type TApprovalVersionRowState = "approved" | "corrections" | "in_approval" | "older" | "withdrawn" | "removed";

export type TApprovalVersionRow = {
  number: number;
  isLatest: boolean;
  state: TApprovalVersionRowState;
  approvedCount: number;
  stepCount: number;
  documentId: string | null;
  documentVersionNumber: number | null;
  createdAt: string;
  createdBy: string | null;
  /** The file was removed (C8d): only the marker is left, with who removed it, when and why. */
  fileRemovedAt: string | null;
  fileRemovedBy: string | null;
  fileRemovalReason: string;
  /** The person may remove the file now, and must give a reason when somebody has decided on the version. */
  canDelete: boolean;
  deleteNeedsReason: boolean;
};

/**
 * The version list, newest first. Only the latest version can still be approved, so older ones are `older` however
 * they ended; the latest is `approved`, `corrections` (requested) or `in_approval`.
 */
export const buildVersionRows = (
  versions: TApprovalVersionSummary[],
  latestApprovedCount?: number
): TApprovalVersionRow[] =>
  versions
    .toSorted((a, b) => b.number - a.number)
    .map((version) => {
      let state: TApprovalVersionRowState = version.withdrawn_at ? "withdrawn" : "older";
      if (version.file_removed_at) state = "removed";
      else if (version.is_latest && !version.withdrawn_at) {
        if (version.approved_at) state = "approved";
        else if (version.review_blocked) state = "corrections";
        else state = "in_approval";
      }
      return {
        number: version.number,
        isLatest: version.is_latest,
        state,
        approvedCount:
          version.is_latest && latestApprovedCount !== undefined ? latestApprovedCount : version.decision_count,
        stepCount: version.step_count,
        documentId: version.document_id,
        documentVersionNumber: version.document_version_number,
        createdAt: version.created_at,
        createdBy: version.created_by,
        fileRemovedAt: version.file_removed_at ?? null,
        fileRemovedBy: version.file_removed_by ?? null,
        fileRemovalReason: version.file_removal_reason ?? "",
        canDelete: !!version.can_delete,
        deleteNeedsReason: !!version.delete_needs_reason,
      };
    });

export const getApprovedStepCount = (approval: Pick<TApproval, "steps">): number =>
  approval.steps.filter((step) => step.status === "approved").length;

export type TApprovalBarLabel =
  | { kind: "corrections" }
  | { kind: "progress"; version: number; approved: number; total: number };

/**
 * The label on the timeline bar of an acceptance: "v2 · 3/5 approved", or "corrections requested". Nothing before the
 * first version.
 */
export const getApprovalBarLabel = (
  approval: Pick<TApproval, "status" | "current_version" | "steps"> | undefined | null
): TApprovalBarLabel | null => {
  if (!approval || approval.current_version === null || approval.status === "preparation") return null;
  if (approval.status === "corrections_requested") return { kind: "corrections" };
  return {
    kind: "progress",
    version: approval.current_version,
    approved: getApprovedStepCount(approval),
    total: approval.steps.length,
  };
};

/** The steps the person may approve now: `my_available_step_ids` of the acceptance, in workflow order. */
export const getMyAvailableSteps = (approval: Pick<TApproval, "steps" | "my_available_step_ids">): TApprovalStep[] => {
  const mine = new Set(approval.my_available_step_ids);
  return approval.steps.filter((step) => mine.has(step.id));
};

export type TApprovalEventParams = {
  number: number | string;
  step: string;
  comment: string;
  kept: number;
  steps: number;
  /** The items a `corrections_answered` event answered. */
  count: number;
  /** Why the file of a version was removed (a `file_removed` event). */
  reason: string;
};

const textOf = (value: unknown): string => (typeof value === "string" ? value : "");
const countOf = (value: unknown): number => (typeof value === "number" && Number.isFinite(value) ? value : 0);

/**
 * The values a history line names: the version, the step, the comment of a request for corrections, and for a new
 * version how many decisions were kept of how many steps. Read out of the event's payload, which a newer server may
 * have extended; anything missing is empty.
 */
export const getApprovalEventParams = (event: Pick<TApprovalEvent, "version" | "payload">): TApprovalEventParams => {
  const payload = event.payload ?? {};
  const number = event.version ?? (typeof payload.number === "number" ? payload.number : "");
  return {
    number,
    step: textOf(payload.step_name),
    comment: textOf(payload.comment),
    kept: countOf(payload.kept),
    steps: countOf(payload.steps),
    count: countOf(payload.count),
    reason: textOf(payload.reason),
  };
};
