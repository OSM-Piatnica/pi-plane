/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

// The acceptance of a work item of kind approval, as `.../issues/<id>/approval/` answers it. See `docs/acceptance.md`.

/** `preparation` until the first version is added, then follows the latest version. */
export type TApprovalStatus = "preparation" | "in_approval" | "corrections_requested" | "approved";

/** The status of a step on the latest version. */
export type TApprovalStepStatus = "locked" | "paused" | "available" | "approved";

/** After all earlier steps, after the steps in `depends_on`, or at any time. */
export type TApprovalUnlockMode = "sequential" | "custom" | "always";

/** One decision on a step. A carried decision was given on `source_version` and carried from `carried_from_version`. */
export type TApprovalDecision = {
  step_id: string;
  decided_by: string | null;
  decided_at: string;
  carried: boolean;
  source_version: number | null;
  carried_from_version: number | null;
};

/** A step as the acceptance says it is now (the workflow of the work item, status on the latest version). */
export type TApprovalStep = {
  id: string;
  /** The work item (kind review) of the step. */
  issue_id: string;
  sequence_id: number;
  name: string;
  approver_id: string | null;
  due_date: string | null;
  unlock_mode: TApprovalUnlockMode;
  depends_on: string[];
  restart_on_new_version: boolean;
  status: TApprovalStepStatus;
  decision: TApprovalDecision | null;
};

/** A version in the list: the summary, without its own workflow. */
export type TApprovalVersionSummary = {
  number: number;
  is_latest: boolean;
  document_version_id: string | null;
  document_id: string | null;
  document_version_number: number | null;
  created_at: string;
  created_by: string | null;
  review_blocked: boolean;
  approved_at: string | null;
  approved_by: string | null;
  step_count: number;
  decision_count: number;
  /** A version sent by mistake and withdrawn (C8b); it keeps its number and stays in the history. */
  withdrawn_at: string | null;
  withdrawn_by: string | null;
  /** The file was removed for good (C8d); the version stays as a marker with its number, decisions and the reason. */
  file_removed_at: string | null;
  file_removed_by: string | null;
  file_removal_reason: string;
  /** This person may remove the file of the version now; `delete_needs_reason` when somebody has decided on it. */
  can_delete: boolean;
  delete_needs_reason: boolean;
};

/** A step of a version's own copy of the workflow (the engine's shape: the approver and due date by `approver`, `due`). */
export type TApprovalSnapshotStep = {
  id: string;
  name: string;
  approver: string | null;
  due: string | null;
  restart: boolean;
  mode: TApprovalUnlockMode;
  depends_on: string[];
};

export type TApprovalAnswerOutcome = "fixed" | "explained";

/** The owner's answer to one item of a request for corrections (C8b). */
export type TApprovalCorrectionAnswer = {
  outcome: TApprovalAnswerOutcome;
  text: string;
  answered_by: string | null;
  answered_at: string;
};

/** One item of a request for corrections: its own reason, or a remark that was open on the version. */
export type TApprovalCorrectionItem = {
  /** Null for the reason of the request itself. */
  annotation_id: string | null;
  kind: "reason" | "remark";
  page: number | null;
  body: string;
  author: string | null;
  resolved: boolean;
  answer: TApprovalCorrectionAnswer | null;
};

export type TApprovalCorrectionRequest = {
  id: string;
  version: number;
  requested_by: string | null;
  comment: string;
  created_at: string;
  items: TApprovalCorrectionItem[];
  answered_count: number;
};

/** What the approvers read next to a version: the requests for corrections on the version before it, answered. */
export type TApprovalPreviousCorrections = {
  version: number;
  requests: TApprovalCorrectionRequest[];
};

/** The body of an answer to one item (`annotation_id` is absent for the request's own reason). */
export type TApprovalAnswerPayload = {
  annotation_id?: string;
  outcome: TApprovalAnswerOutcome;
  text?: string;
};

/** One version with the workflow and the decisions it was approved under. */
export type TApprovalVersionDetail = TApprovalVersionSummary & {
  workflow: TApprovalSnapshotStep[];
  decisions: TApprovalDecision[];
  correction_requests: TApprovalCorrectionRequest[];
  previous_corrections: TApprovalPreviousCorrections | null;
};

export type TApproval = {
  id: string;
  issue_id: string;
  status: TApprovalStatus;
  document_id: string | null;
  current_version: number | null;
  latest_version: TApprovalVersionSummary | null;
  steps: TApprovalStep[];
  available_step_ids: string[];
  my_available_step_ids: string[];
  /** The steps without a decision on the latest version that the caller may start to hand over (C8a). */
  delegable_step_ids: string[];
  can_configure: boolean;
  can_request_corrections: boolean;
  /** The latest version can be withdrawn by this person now (C8b). */
  can_withdraw_version: boolean;
};

/** The answer to a workflow change: the acceptance, and whether decisions were reset. */
export type TApprovalWorkflowResult = TApproval & { reset: boolean; changed: boolean };

/** A step of a workflow request. A step without `id` is new; `depends_on` names steps by `id`, or new ones by `key`. */
export type TApprovalStepPayload = {
  id?: string;
  key?: string;
  name: string;
  approver_id: string;
  due_date?: string | null;
  unlock_mode: TApprovalUnlockMode;
  depends_on: string[];
  restart_on_new_version: boolean;
};

export type TApprovalEventVerb =
  | "created"
  | "version_added"
  | "step_approved"
  | "approved"
  | "corrections_requested"
  | "workflow_changed"
  | "approvals_reset"
  | "delegated"
  | "corrections_answered"
  | "version_withdrawn"
  | "escalated"
  | "file_removed";

export type TApprovalEvent = {
  id: string;
  verb: TApprovalEventVerb;
  actor: string | null;
  version: number | null;
  payload: Record<string, unknown>;
  created_at: string;
};

/** `{"error": message, "error_code": code}` of the approval endpoints. */
export type TApprovalError = { error?: string; error_code?: string };

/** A person suggested as the approver of a step, from the RACI approver departments (C8a). Names come from the members. */
export type TApproverSuggestion = {
  id: string;
  name: string;
  department_id: string | null;
  department_order: number;
  is_guest: boolean;
  /** Already approves a step of this workflow. */
  already_approver: boolean;
};

/** `.../approval/approver-suggestions/`: empty `people` while RACI is off or no department approves the work item. */
export type TApproverSuggestions = {
  raci_enabled: boolean;
  /** Where the approver departments come from: the work item, or its parent. */
  source: "issue" | "parent" | null;
  departments: { id: string; name: string; code: string }[];
  people: TApproverSuggestion[];
};

/** Someone a step can be handed to (C8a). */
export type TDelegationCandidate = { id: string; department_id: string | null };
