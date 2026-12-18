/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { TIssuePriorities } from "./issues";

/** One step of the acceptance a template starts: approved by a person of a group, chosen when it is created. */
export type TWorkItemTemplateWorkflowStep = {
  key: string;
  name: string;
  approver_group_id: string;
  /** Days after the acceptance is created */
  due_offset_days?: number | null;
  unlock_mode?: "sequential" | "custom" | "always";
  depends_on?: string[];
  restart_on_new_version?: boolean;
};

/** A step for a project: the people who may approve it there. `unresolved` when nobody may. */
export type TWorkItemTemplateResolvedStep = TWorkItemTemplateWorkflowStep & {
  approver_group_name: string;
  candidates: { id: string; display_name: string }[];
  unresolved: boolean;
};

/**
 * Pre-filled work item fields stored on a template (strict subset of create payload).
 */
export type TWorkItemTemplatePayload = {
  name?: string;
  description_html?: string;
  type_id?: string | null;
  state_id?: string | null;
  priority?: TIssuePriorities | null;
  label_ids?: string[];
  assignee_ids?: string[];
  estimate_point?: string | null;
  cycle_id?: string | null;
  module_ids?: string[] | null;
  start_date?: string | null;
  finish_date?: string | null;
  target_date?: string | null;
  /** The steps of the acceptance this template starts; such a template has no `type_id` */
  workflow?: TWorkItemTemplateWorkflowStep[];
};

export type TWorkItemTemplateResolvedPayload = Omit<TWorkItemTemplatePayload, "workflow"> & {
  workflow?: TWorkItemTemplateResolvedStep[];
};

export type TWorkItemTemplate = {
  id: string;
  name: string;
  description: string;
  payload: TWorkItemTemplatePayload;
  project_id: string | null;
  sort_order: number;
  created_at: string;
  updated_at: string;
  /** Present when `for_project` query was used. */
  resolved_payload?: TWorkItemTemplateResolvedPayload;
};
