/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

/** What the timeline draws for a work item: a bar, or a labeled marker when only one end of its span is set. */
export type TGanttBlockShape = "bar" | "partial-marker";

/**
 * A work item with only a start or only a finish gets a labeled marker, never a bar with an invented end. A rolled-up
 * work item always gets its bar: its dates come from the work items below.
 */
export const getGanttBlockShape = (
  dates: { startDate?: string | null; finishDate?: string | null },
  isRolledUp: boolean
): TGanttBlockShape => {
  const hasStart = !!dates.startDate;
  const hasFinish = !!dates.finishDate;
  return hasStart !== hasFinish && !isRolledUp ? "partial-marker" : "bar";
};

/** Which end of the span a partial marker is missing: its label sits on the side of the end that is set. */
export const getPartialMarkerSide = (startDate?: string | null): "start-only" | "finish-only" =>
  startDate ? "start-only" : "finish-only";

/** The epic's progress text needs room on the bar: from two days. */
export const showEpicProgressText = (durationDays: number): boolean => durationDays >= 2;
