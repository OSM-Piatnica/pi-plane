/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { TScheduleAnalysisItem, TWorkItemDateMode } from "@plane/types";

/**
 * Date modes (SPEC-03) say which of a work item's dates are firm; the server enforces what follows from them
 * (`plane.utils.work_item_date_modes`). These helpers decide what the web app shows for them.
 */

export const WORK_ITEM_DATE_MODES: TWorkItemDateMode[] = ["both", "start_known", "deadline_known"];

/** The translation key of each mode's name. */
export const DATE_MODE_LABEL_KEYS: Record<TWorkItemDateMode, string> = {
  both: "date_modes.both",
  start_known: "date_modes.start_known",
  deadline_known: "date_modes.deadline_known",
};

type TDatedWorkItem = {
  date_mode?: TWorkItemDateMode | null;
  is_external_wait?: boolean | null;
  start_date?: string | null;
  finish_date?: string | null;
  target_date?: string | null;
};

/** The mode of a work item; `both` for one without (an older answer of the server, a draft). */
export const getDateMode = (workItem: TDatedWorkItem | undefined): TWorkItemDateMode => {
  const mode = workItem?.date_mode;
  return mode && WORK_ITEM_DATE_MODES.includes(mode) ? mode : "both";
};

export type TDateModeHints = {
  /** Start known, finish an estimate: the bar fades out and ends with "?". */
  isFinishEstimated: boolean;
  /** Due date known, start an estimate: the bar is outlined, with a window up to the due date. */
  isStartEstimated: boolean;
  /** A wait on someone outside the organisation: the bar is hatched. */
  isExternalWait: boolean;
  /** For `deadline_known`: the latest start that still meets the due dates, when the analysis gives one. */
  latestStart: string | undefined;
  /** For `deadline_known`: what comes before pushes the earliest finish past the due date. */
  missesDueDate: boolean;
  /** For `deadline_known` without a due date: the only firm date is missing. */
  isDueDateMissing: boolean;
};

/**
 * What the timeline and the work item detail show for the mode of a work item. A completed or cancelled one shows
 * nothing of it, as its dates are what happened. `analysisItem` is the schedule analysis of the work item, if loaded.
 */
export const getDateModeHints = (
  workItem: TDatedWorkItem | undefined,
  analysisItem?: TScheduleAnalysisItem,
  isClosed = false
): TDateModeHints => {
  const mode = getDateMode(workItem);
  const isOpen = !isClosed;
  const isStartEstimated = isOpen && mode === "deadline_known";
  const target = workItem?.target_date ?? undefined;
  return {
    isFinishEstimated: isOpen && mode === "start_known",
    isStartEstimated,
    isExternalWait: !!workItem?.is_external_wait,
    latestStart: isStartEstimated ? (analysisItem?.latest_start_for_due ?? undefined) : undefined,
    // dates are ISO "YYYY-MM-DD" strings, so they compare as text
    missesDueDate: isStartEstimated && !!target && !!analysisItem && analysisItem.earliest_finish > target,
    isDueDateMissing: isStartEstimated && !target,
  };
};

/** A relation broken only through an estimated finish, saved with a warning (`relation_warnings` of the API). */
export type TRelationEstimateWarning = {
  warning_code: "relation_date_estimate";
  relation_type: string;
  issue_ref: string;
  related_ref: string;
  lag_days?: number;
};

/** The relation warnings of an update's answer, or an empty list. */
export const getRelationWarnings = (response: unknown): TRelationEstimateWarning[] => {
  if (!response || typeof response !== "object") return [];
  const warnings = (response as { relation_warnings?: unknown }).relation_warnings;
  if (!Array.isArray(warnings)) return [];
  return warnings.filter(
    (warning): warning is TRelationEstimateWarning =>
      !!warning &&
      typeof warning === "object" &&
      (warning as { warning_code?: unknown }).warning_code === "relation_date_estimate" &&
      typeof (warning as { issue_ref?: unknown }).issue_ref === "string" &&
      typeof (warning as { related_ref?: unknown }).related_ref === "string"
  );
};
