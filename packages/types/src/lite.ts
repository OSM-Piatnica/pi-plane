/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { TIssuePriorities } from "./issues";
import type { TStateGroups } from "./state";

/**
 * A work item on the Lite board, as the workspace work item list (`GET /api/workspaces/<slug>/issues/`) returns
 * it; only the fields the board reads (`docs/lite.md`).
 */
export type TLiteBoardIssue = {
  id: string;
  name: string;
  sequence_id: number;
  project_id: string;
  state_id: string;
  state__group: TStateGroups | null;
  priority: TIssuePriorities | null;
  start_date: string | null;
  finish_date: string | null;
  target_date: string | null;
  completed_at: string | null;
  assignee_ids: string[];
};

/** The columns of the Lite board */
export type TLiteBoardColumnKey = "todo" | "in_progress" | "done";

/** What the Lite quick add sends */
export type TLiteQuickAddData = {
  name: string;
  project_id: string;
  /** Due date, `YYYY-MM-DD` */
  target_date: string | null;
  /** The work item the new one comes after: it gets a "blocked by" relation to it, and nothing else */
  after_issue_id: string | null;
};
