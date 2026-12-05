/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { TApprovalStatus } from "./approval";

// The workspace list of acceptances of the Approvals app, as `GET /api/workspaces/<slug>/approvals/` answers it.
// See `docs/approvals-app.md`.

/** "Waiting for my approval", "Owned by me" and "All" */
export type TApprovalListSection = "all" | "waiting" | "owned";

/** Shown as cards, as a board by stage, or as a table */
export type TApprovalListView = "cards" | "board" | "list";

export type TApprovalListOrder = "due" | "-updated" | "name";

/** The status of a step on a card, read from the state group of its sub-item */
export type TApprovalListStepStatus = "approved" | "available" | "waiting";

export type TApprovalListStep = {
  id: string;
  name: string;
  approver_id: string | null;
  due_date: string | null;
  status: TApprovalListStepStatus;
};

/** The file of the latest version, for the thumbnail */
export type TApprovalListDocument = {
  id: string;
  name: string;
  mime_type: string;
  version_number: number | null;
};

export type TApprovalListItem = {
  /** The id of the acceptance */
  id: string;
  /** The acceptance work item */
  issue_id: string;
  project_id: string;
  project_identifier: string;
  sequence_id: number;
  name: string;
  /** The stage of the card */
  status: TApprovalStatus;
  due_date: string | null;
  created_at: string;
  updated_at: string;
  owner_ids: string[];
  current_version: number | null;
  version_count: number;
  document: TApprovalListDocument | null;
  steps: TApprovalListStep[];
  step_count: number;
  approved_step_count: number;
  my_available_step_ids: string[];
};

export type TApprovalListFilters = {
  stages: TApprovalStatus[];
  project: string | undefined;
  owner: string | undefined;
  approver: string | undefined;
  /** `YYYY-MM-DD` */
  dueFrom: string | undefined;
  dueTo: string | undefined;
  overdue: boolean;
  search: string;
  orderBy: TApprovalListOrder;
};

export type TApprovalListResponse = {
  count: number;
  limit: number;
  offset: number;
  today: string;
  stages: TApprovalStatus[];
  section_counts: Record<TApprovalListSection, number>;
  stage_counts: Record<TApprovalStatus, number>;
  results: TApprovalListItem[];
};
