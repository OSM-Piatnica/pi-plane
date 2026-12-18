/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type {
  TApprovalListDocument,
  TApprovalListFilters,
  TApprovalListItem,
  TApprovalListSection,
  TApprovalListStep,
  TApprovalStatus,
} from "@plane/types";

/** The columns of the board, and the order of the stage filter: the life of an acceptance (`docs/approvals-app.md`) */
export const APPROVAL_STAGES: readonly TApprovalStatus[] = [
  "preparation",
  "in_approval",
  "corrections_requested",
  "approved",
];

export const APPROVAL_LIST_SECTIONS: readonly TApprovalListSection[] = ["waiting", "owned", "all"];

export const EMPTY_APPROVAL_FILTERS: TApprovalListFilters = {
  stages: [],
  project: undefined,
  owner: undefined,
  approver: undefined,
  dueFrom: undefined,
  dueTo: undefined,
  overdue: false,
  search: "",
  orderBy: "due",
};

/** The number of filters in use (the order is not one) */
export const countActiveFilters = (filters: TApprovalListFilters): number =>
  [
    filters.stages.length > 0,
    !!filters.project,
    !!filters.owner,
    !!filters.approver,
    !!filters.dueFrom,
    !!filters.dueTo,
    filters.overdue,
    filters.search.trim().length > 0,
  ].filter(Boolean).length;

/** The query of one page of the list; what is not in use is left out */
export const buildApprovalListQuery = (
  section: TApprovalListSection,
  filters: TApprovalListFilters,
  paging: { limit: number; offset: number }
): Record<string, string | number> => {
  const query: Record<string, string | number> = {
    section,
    order_by: filters.orderBy,
    limit: paging.limit,
    offset: paging.offset,
  };
  if (filters.stages.length > 0) query.stage = filters.stages.join(",");
  if (filters.project) query.project = filters.project;
  if (filters.owner) query.owner = filters.owner;
  if (filters.approver) query.approver = filters.approver;
  if (filters.dueFrom) query.due_from = filters.dueFrom;
  if (filters.dueTo) query.due_to = filters.dueTo;
  if (filters.overdue) query.overdue = "true";
  const search = filters.search.trim();
  if (search) query.search = search;
  return query;
};

/** What a card shows, worked out from an item */
export type TApprovalCard = {
  id: string;
  projectId: string;
  /** The acceptance work item */
  issueId: string;
  /** `ACC-12` */
  key: string;
  name: string;
  stage: TApprovalStatus;
  /** The version number, or null before the first version */
  version: number | null;
  versionCount: number;
  ownerIds: string[];
  dueDate: string | null;
  isOverdue: boolean;
  approvedSteps: number;
  totalSteps: number;
  /** The steps that can be approved now, with who approves them */
  availableSteps: TApprovalListStep[];
  /** One of my steps can be approved now */
  waitingForMe: boolean;
  /** The file of the latest version, for the thumbnail */
  document: TApprovalListDocument | null;
};

export const getApprovalItemKey = (item: Pick<TApprovalListItem, "project_identifier" | "sequence_id">): string =>
  `${item.project_identifier}-${item.sequence_id}`;

/** An acceptance is late when it is not approved and its due date (`YYYY-MM-DD`) is before `today` */
export const isApprovalOverdue = (item: Pick<TApprovalListItem, "status" | "due_date">, today: string): boolean =>
  !!item.due_date && item.status !== "approved" && item.due_date < today;

export const buildApprovalCard = (item: TApprovalListItem, today: string): TApprovalCard => ({
  id: item.id,
  projectId: item.project_id,
  issueId: item.issue_id,
  key: getApprovalItemKey(item),
  name: item.name,
  stage: item.status,
  version: item.current_version,
  versionCount: item.version_count,
  ownerIds: item.owner_ids,
  dueDate: item.due_date,
  isOverdue: isApprovalOverdue(item, today),
  approvedSteps: item.approved_step_count,
  totalSteps: item.step_count,
  availableSteps: item.steps.filter((step) => step.status === "available"),
  waitingForMe: item.my_available_step_ids.length > 0,
  document: item.document,
});

export type TApprovalColumn = { stage: TApprovalStatus; cards: TApprovalCard[] };

/** The cards in the columns of the board; every stage has a column, in order, and keeps the order of the list */
export const groupCardsByStage = (cards: TApprovalCard[]): TApprovalColumn[] =>
  APPROVAL_STAGES.map((stage) => ({ stage, cards: cards.filter((card) => card.stage === stage) }));

/**
 * A cell of the CSV file. A value that a spreadsheet would read as a formula (it starts with `=`, `+`, `-`, `@`, a tab
 * or a carriage return) gets a leading apostrophe, as in the Studio prototype. Quotes are doubled.
 */
export const toCsvCell = (value: string | number | null | undefined): string => {
  const text = value === null || value === undefined ? "" : String(value);
  const safe = /^[=+@\-\t\r]/.test(text) ? `'${text}` : text;
  return `"${safe.replaceAll('"', '""')}"`;
};

export type TApprovalCsvLabels = {
  /** The header of each column, already translated */
  headers: string[];
  /** The stage as text, in the language of the interface */
  stage: (stage: TApprovalStatus) => string;
  /** The name of a person, from their id */
  person: (id: string) => string;
};

/** A cell of the export table: text, or a number (the version) */
export type TApprovalExportCell = string | number;

/** Index of the due date column in the rows of {@link buildApprovalsRows}, an ISO day (`2027-06-09`) or empty */
export const APPROVAL_EXPORT_DUE_DATE_COLUMN = 5;

/**
 * The rows of the export, the same for the CSV and the Excel file: key, name, stage, version, steps approved, due
 * date, owners, who can approve now.
 */
export const buildApprovalsRows = (items: TApprovalListItem[], labels: TApprovalCsvLabels): TApprovalExportCell[][] =>
  items.map((item) => [
    getApprovalItemKey(item),
    item.name,
    labels.stage(item.status),
    item.current_version ?? "",
    `${item.approved_step_count}/${item.step_count}`,
    item.due_date ?? "",
    item.owner_ids.map(labels.person).join(", "),
    item.steps
      .filter((step) => step.status === "available" && step.approver_id)
      .map((step) => labels.person(step.approver_id as string))
      .join(", "),
  ]);

/**
 * The list as a CSV file: `;` as the separator and a byte order mark, as Excel in Polish expects, `\r\n` between the
 * rows.
 */
export const buildApprovalsCsv = (items: TApprovalListItem[], labels: TApprovalCsvLabels): string =>
  `\uFEFF${[labels.headers, ...buildApprovalsRows(items, labels)].map((row) => row.map(toCsvCell).join(";")).join("\r\n")}`;
