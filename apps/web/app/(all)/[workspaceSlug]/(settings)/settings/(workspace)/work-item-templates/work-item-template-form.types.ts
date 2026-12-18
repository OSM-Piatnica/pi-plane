/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { TIssue, TWorkItemTemplateWorkflowStep } from "@plane/types";

export type TWorkItemTemplateFormFields = {
  templateName: string;
  templateNote: string;
  projectId: string | null;
  workItemName: string;
  workItemDescriptionPlain: string;
  /** The steps of the acceptance the template starts; none: an ordinary template */
  workflow: TWorkItemTemplateWorkflowStep[];
} & Pick<
  TIssue,
  | "type_id"
  | "state_id"
  | "priority"
  | "assignee_ids"
  | "label_ids"
  | "cycle_id"
  | "module_ids"
  | "estimate_point"
  | "start_date"
  | "finish_date"
  | "target_date"
>;
