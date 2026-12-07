/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { addDays, format, parseISO, startOfWeek } from "date-fns";
import type { IState, TLiteBoardColumnKey, TLiteBoardIssue, TStateGroups } from "@plane/types";

export type TLiteBoardColumn = {
  key: TLiteBoardColumnKey;
  /** The state groups whose work items the column shows */
  groups: readonly TStateGroups[];
  /**
   * Where a work item dropped on the column goes, when the project's default state is not in the column: the
   * first state of the first of these groups that the project has
   */
  targetGroups: readonly TStateGroups[];
};

/** The three columns of the Lite board, in order. Cancelled work items are not on the board. */
export const LITE_BOARD_COLUMNS: readonly TLiteBoardColumn[] = [
  { key: "todo", groups: ["backlog", "unstarted"], targetGroups: ["unstarted", "backlog"] },
  { key: "in_progress", groups: ["started"], targetGroups: ["started"] },
  { key: "done", groups: ["completed"], targetGroups: ["completed"] },
];

/** The state groups the board asks for: open ones, and completed ones of the last days */
export const LITE_BOARD_OPEN_GROUPS: readonly TStateGroups[] = ["backlog", "unstarted", "started"];

/** How many days back the Done column reaches */
export const LITE_BOARD_DONE_DAYS = 14;

/** The drag data type that carries a work item between the board's columns */
export const LITE_BOARD_DRAG_TYPE = "application/x-pi-plane-lite-issue";

/** Days in the calendar strip */
export const LITE_CALENDAR_STRIP_DAYS = 14;

export const getLiteBoardColumn = (key: TLiteBoardColumnKey): TLiteBoardColumn =>
  LITE_BOARD_COLUMNS.find((column) => column.key === key) ?? LITE_BOARD_COLUMNS[0];

/** The column a state group belongs to, or undefined for cancelled (and unknown) work items */
export const getLiteBoardColumnKey = (group: TStateGroups | null | undefined): TLiteBoardColumnKey | undefined =>
  group ? LITE_BOARD_COLUMNS.find((column) => column.groups.includes(group))?.key : undefined;

/**
 * The state a work item gets when it is moved to `column`: the project's default state of that group. That is
 * the project's default state when it lies in the column (it is usually the default of "To do"), otherwise the
 * first state, by order, of the column's first group the project has. Undefined when the project has no state
 * for the column.
 */
export function getLiteBoardTargetStateId(
  projectStates: readonly IState[] | undefined,
  columnKey: TLiteBoardColumnKey
): string | undefined {
  if (!projectStates?.length) return undefined;
  const column = getLiteBoardColumn(columnKey);
  const columnGroups = new Set<TStateGroups>(column.groups);
  const projectDefault = projectStates.find((state) => state.default && columnGroups.has(state.group));
  if (projectDefault) return projectDefault.id;
  for (const group of column.targetGroups) {
    const first = projectStates.filter((state) => state.group === group).toSorted((a, b) => a.sequence - b.sequence)[0];
    if (first) return first.id;
  }
  return undefined;
}

const compareDates = (a: string | null, b: string | null): number => {
  if (a === b) return 0;
  if (!a) return 1;
  if (!b) return -1;
  return a < b ? -1 : 1;
};

/**
 * The work items of each column. Open ones by due date, then planned start (empty dates last); done ones with
 * the latest completed first.
 */
export function groupLiteBoardIssues(
  issues: readonly TLiteBoardIssue[]
): Record<TLiteBoardColumnKey, TLiteBoardIssue[]> {
  const columns: Record<TLiteBoardColumnKey, TLiteBoardIssue[]> = { todo: [], in_progress: [], done: [] };
  for (const issue of issues) {
    const key = getLiteBoardColumnKey(issue.state__group);
    if (key) columns[key].push(issue);
  }
  const byDates = (a: TLiteBoardIssue, b: TLiteBoardIssue) =>
    compareDates(a.target_date, b.target_date) ||
    compareDates(a.start_date, b.start_date) ||
    a.sequence_id - b.sequence_id;
  columns.todo.sort(byDates);
  columns.in_progress.sort(byDates);
  columns.done.sort((a, b) => compareDates(b.completed_at, a.completed_at));
  return columns;
}

export type TLiteCalendarDay = {
  /** `YYYY-MM-DD` */
  date: string;
  isToday: boolean;
  isWeekend: boolean;
  /** Open work items due that day */
  issues: TLiteBoardIssue[];
};

/**
 * Two weeks of days from the start of the current week (`weekStartsOn`: 0 Sunday, 1 Monday, ...), each with the
 * open work items due that day.
 */
export function buildLiteCalendarStrip(
  today: string,
  issues: readonly TLiteBoardIssue[],
  weekStartsOn: 0 | 1 | 2 | 3 | 4 | 5 | 6 = 1
): TLiteCalendarDay[] {
  const first = startOfWeek(parseISO(today), { weekStartsOn });
  const open = issues.filter((issue) => issue.state__group && LITE_BOARD_OPEN_GROUPS.includes(issue.state__group));
  return Array.from({ length: LITE_CALENDAR_STRIP_DAYS }, (_, index) => {
    const day = addDays(first, index);
    const date = format(day, "yyyy-MM-dd");
    return {
      date,
      isToday: date === today,
      isWeekend: day.getDay() === 0 || day.getDay() === 6,
      issues: open.filter((issue) => issue.target_date?.slice(0, 10) === date),
    };
  });
}

/** `YYYY-MM-DD` of a day, in the browser's time zone */
export const toLiteDay = (date: Date): string => format(date, "yyyy-MM-dd");

/** The date from which the Done column shows completed work items */
export const getLiteBoardDoneSince = (today: string): string =>
  format(addDays(parseISO(today), -LITE_BOARD_DONE_DAYS), "yyyy-MM-dd");
