/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { TIssuePriorities } from "./issues";
import type { TStateGroups } from "./state";

/** A work item as the focus endpoint returns it (`docs/focus.md`) */
export type TFocusIssue = {
  id: string;
  name: string;
  sequence_id: number;
  project_id: string;
  project_identifier: string;
  state_id: string;
  state_group: TStateGroups;
  priority: TIssuePriorities | null;
  start_date: string | null;
  finish_date: string | null;
  target_date: string | null;
  assignee_ids: string[];
  group_assignee_ids: string[];
};

export type TFocusRelationType = "blocked_by" | "start_after" | "finish_after" | "finish_after_start";

/** A predecessor that holds a work item up, or one of mine that holds up someone else's */
export type TFocusLink = {
  relation_type: TFocusRelationType;
  holds: "start" | "finish";
  issue: TFocusIssue;
};

export type TFocusNextIssue = TFocusIssue & { startable: boolean };
export type TFocusBlockedIssue = TFocusIssue & { blocked_by: TFocusLink[]; hidden_blocked_by_count: number };
export type TFocusWaitingIssue = TFocusIssue & { waiting_on: TFocusLink[]; hidden_waiting_on_count: number };
export type TFocusApprovalIssue = TFocusIssue & {
  approver_department_ids: string[];
  /** Set on the approval steps of acceptances (roadmap C1); Lite does not read it yet */
  approval_step?: unknown;
};
export type TFocusOverdueIssue = TFocusIssue & { overdue: ("due" | "finish")[] };

export type TFocusSection<T extends TFocusIssue = TFocusIssue> = { count: number; items: T[] };

/** `GET /api/workspaces/<slug>/focus/` */
export type TFocus = {
  today: string;
  department_ids: string[];
  raci_enabled: boolean;
  next: TFocusSection<TFocusNextIssue>;
  blocked: TFocusSection<TFocusBlockedIssue>;
  waiting_on_us: TFocusSection<TFocusWaitingIssue>;
  to_approve: TFocusSection<TFocusApprovalIssue>;
  overdue: TFocusSection<TFocusOverdueIssue>;
};
