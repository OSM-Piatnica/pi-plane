/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { describe, expect, it, vi } from "vitest";
import { ISSUE_DISPLAY_FILTERS_BY_PAGE } from "@plane/constants";
import { workItemFiltersAdapter } from "@plane/shared-state";
import type { TScheduleAnalysisItem, TWorkItemFilterProperty } from "@plane/types";
import { WORK_ITEM_FILTER_PROPERTY_KEYS } from "@plane/types";
import { createConditionNode, getExternalWaitFilterConfig } from "@plane/utils";
import { getDateMode, getDateModeHints, getRelationWarnings } from "@/helpers/work-item-date-mode.helper";
import { emitRelationWarnings, onRelationWarnings } from "@/lib/work-item-date-notices";

const analysed = (overrides: Partial<TScheduleAnalysisItem> = {}): TScheduleAnalysisItem => ({
  earliest_start: "2027-06-07",
  earliest_finish: "2027-06-09",
  latest_start: "2027-06-07",
  latest_finish: "2027-06-09",
  total_float: 0,
  is_critical: false,
  is_fixed: false,
  needed_by: null,
  latest_start_for_due: "2027-06-14",
  ...overrides,
});

describe("date modes", () => {
  it("reads a missing or unknown mode as both", () => {
    expect(getDateMode(undefined)).toBe("both");
    expect(getDateMode({})).toBe("both");
    expect(getDateMode({ date_mode: "sometimes" as never })).toBe("both");
    expect(getDateMode({ date_mode: "start_known" })).toBe("start_known");
  });

  it("marks the estimated finish of start_known", () => {
    const hints = getDateModeHints({ date_mode: "start_known", start_date: "2027-06-07" });
    expect(hints.isFinishEstimated).toBe(true);
    expect(hints.isStartEstimated).toBe(false);
    expect(hints.latestStart).toBeUndefined();
  });

  it("gives deadline_known the latest start of the analysis and says when the due date is missed", () => {
    const item = { date_mode: "deadline_known" as const, target_date: "2027-06-16" };
    expect(getDateModeHints(item, analysed())).toMatchObject({
      isStartEstimated: true,
      latestStart: "2027-06-14",
      missesDueDate: false,
      isDueDateMissing: false,
    });
    expect(getDateModeHints(item, analysed({ earliest_finish: "2027-06-18" })).missesDueDate).toBe(true);
    // no analysis loaded: no latest start, and nothing is said about the due date
    expect(getDateModeHints(item).latestStart).toBeUndefined();
    expect(getDateModeHints({ date_mode: "deadline_known" }).isDueDateMissing).toBe(true);
  });

  it("shows nothing of the mode once the work item is closed, but keeps the external wait", () => {
    const hints = getDateModeHints({ date_mode: "start_known", is_external_wait: true }, undefined, true);
    expect(hints.isFinishEstimated).toBe(false);
    expect(hints.isExternalWait).toBe(true);
  });
});

describe("relation warnings", () => {
  it("are read from the answer of an update", () => {
    const warning = {
      warning_code: "relation_date_estimate",
      relation_type: "blocking",
      issue_ref: "DEMO-1",
      related_ref: "DEMO-2",
      lag_days: 0,
    };
    expect(getRelationWarnings({ date_notices: [], relation_warnings: [warning, { warning_code: "other" }] })).toEqual([
      warning,
    ]);
    expect(getRelationWarnings(undefined)).toEqual([]);
    expect(getRelationWarnings({ message: "ok" })).toEqual([]);
  });

  it("reach the listeners, and an empty list reaches none", () => {
    const listener = vi.fn();
    const unsubscribe = onRelationWarnings(listener);
    emitRelationWarnings([]);
    expect(listener).not.toHaveBeenCalled();
    const warnings = getRelationWarnings({
      relation_warnings: [
        { warning_code: "relation_date_estimate", relation_type: "blocking", issue_ref: "A-1", related_ref: "A-2" },
      ],
    });
    emitRelationWarnings(warnings);
    expect(listener).toHaveBeenCalledWith(warnings);
    unsubscribe();
  });
});

describe("the waiting on external parties filter", () => {
  const config = getExternalWaitFilterConfig<TWorkItemFilterProperty>("is_external_wait")({
    isEnabled: true,
    allowedOperators: new Set(["exact", "in", "range"]),
    allowNegative: false,
  });

  it("is a work item filter of the project lists and the personal lists", () => {
    expect(WORK_ITEM_FILTER_PROPERTY_KEYS).toContain("is_external_wait");
    expect(ISSUE_DISPLAY_FILTERS_BY_PAGE.issues.filters).toContain("is_external_wait");
    expect(ISSUE_DISPLAY_FILTERS_BY_PAGE.my_issues.filters).toContain("is_external_wait");
    expect(config.id).toBe("is_external_wait");
    expect(config.isEnabled).toBe(true);
  });

  it("goes to the API as is_external_wait__exact", () => {
    const node = createConditionNode({ property: "is_external_wait", operator: "exact", value: "true" });
    expect(workItemFiltersAdapter.toExternal(node)).toEqual({ is_external_wait__exact: "true" });
  });
});
