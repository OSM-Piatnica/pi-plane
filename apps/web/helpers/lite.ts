/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { TFocus, TFocusIssue, TFocusLink } from "@plane/types";

/** The sections of the Lite home ("Today and next"), in the order they are shown (`docs/lite.md`) */
export const LITE_HOME_SECTION_KEYS = ["now", "waiting_on_others", "waiting_on_me", "to_approve", "overdue"] as const;
export type TLiteHomeSectionKey = (typeof LITE_HOME_SECTION_KEYS)[number];

export type TLiteHomeRow = {
  issue: TFocusIssue;
  /** Waiting on someone: what holds my work item up. Someone is waiting on me: mine that hold theirs up. */
  links: TFocusLink[];
  /** Links to work items the person may not see; counted, not shown */
  hiddenLinkCount: number;
  /** Overdue: which date has passed */
  overdue: ("due" | "finish")[];
  /** To do now: the work item may start, but its planned start is after today */
  startsLater: boolean;
};

export type TLiteHomeSection = {
  key: TLiteHomeSectionKey;
  rows: TLiteHomeRow[];
  /** Work items in the section, including those beyond the rows shown */
  count: number;
  /** More work items match than the rows shown; the rest are in the Projects app */
  isTruncated: boolean;
};

const row = (issue: TFocusIssue, extra: Partial<TLiteHomeRow> = {}): TLiteHomeRow => ({
  issue,
  links: [],
  hiddenLinkCount: 0,
  overdue: [],
  startsLater: false,
  ...extra,
});

/** Dates of the focus endpoint are `YYYY-MM-DD`, so they compare as strings */
export const isAfterDay = (date: string | null | undefined, day: string): boolean => !!date && date > day;

/**
 * Turns the focus lists into the sections of the Lite home:
 *
 * - **To do now**: my open work items that nothing holds up in their start (`next` with `startable`); the API
 *   lists the startable ones first, so the rows shown are the first of them whatever the limit.
 * - **Waiting on someone**: `blocked`, with what holds each one up.
 * - **Someone is waiting on me**: `waiting_on_us`, with mine that hold each one up.
 * - **To approve**: `to_approve`; left out while RACI is off in the workspace and the list is empty.
 * - **Overdue**: `overdue`, with the dates that have passed.
 */
export function buildLiteHomeSections(focus: TFocus): TLiteHomeSection[] {
  const startable = focus.next.items.filter((issue) => issue.startable);
  // the count of `next` includes the work items that cannot start; the startable ones come first, so a list
  // that ends in a startable item may have more of them beyond the limit
  const nowTruncated =
    focus.next.count > focus.next.items.length && startable.length === focus.next.items.length && startable.length > 0;

  const sections: TLiteHomeSection[] = [
    {
      key: "now",
      rows: startable.map((issue) => row(issue, { startsLater: isAfterDay(issue.start_date, focus.today) })),
      count: startable.length,
      isTruncated: nowTruncated,
    },
    {
      key: "waiting_on_others",
      rows: focus.blocked.items.map((issue) =>
        row(issue, { links: issue.blocked_by, hiddenLinkCount: issue.hidden_blocked_by_count })
      ),
      count: focus.blocked.count,
      isTruncated: focus.blocked.count > focus.blocked.items.length,
    },
    {
      key: "waiting_on_me",
      rows: focus.waiting_on_us.items.map((issue) =>
        row(issue, { links: issue.waiting_on, hiddenLinkCount: issue.hidden_waiting_on_count })
      ),
      count: focus.waiting_on_us.count,
      isTruncated: focus.waiting_on_us.count > focus.waiting_on_us.items.length,
    },
    {
      key: "to_approve",
      rows: focus.to_approve.items.map((issue) => row(issue)),
      count: focus.to_approve.count,
      isTruncated: focus.to_approve.count > focus.to_approve.items.length,
    },
    {
      key: "overdue",
      rows: focus.overdue.items.map((issue) => row(issue, { overdue: issue.overdue })),
      count: focus.overdue.count,
      isTruncated: focus.overdue.count > focus.overdue.items.length,
    },
  ];
  return sections.filter((section) => section.key !== "to_approve" || focus.raci_enabled || section.count > 0);
}

/** True when every section is empty */
export const isLiteHomeEmpty = (sections: TLiteHomeSection[]): boolean =>
  sections.every((section) => section.count === 0);

/**
 * The message of an API error for a toast: the `error` or `detail` text the API sends, or the first message of a
 * field error, else `fallback`.
 */
export function getLiteErrorMessage(error: unknown, fallback: string): string {
  if (!error || typeof error !== "object") return fallback;
  const data = error as Record<string, unknown>;
  for (const key of ["error", "detail"]) {
    const value = data[key];
    if (typeof value === "string" && value) return value;
  }
  for (const value of Object.values(data)) {
    if (typeof value === "string" && value) return value;
    if (Array.isArray(value) && typeof value[0] === "string") return value[0];
  }
  return fallback;
}

/** `ABC-12` */
export const getFocusIssueKey = (issue: Pick<TFocusIssue, "project_identifier" | "sequence_id">): string =>
  `${issue.project_identifier}-${issue.sequence_id}`;
