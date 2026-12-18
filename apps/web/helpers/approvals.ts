/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { TApprovalListSection, TApprovalListView } from "@plane/types";
import { APPROVAL_LIST_SECTIONS } from "@plane/utils";

/** The section named in `?section=`; "all" when it is missing or unknown */
export const parseApprovalSection = (value: string | null | undefined): TApprovalListSection =>
  APPROVAL_LIST_SECTIONS.find((section) => section === value) ?? "all";

/** The Approvals app at `/:workspaceSlug/approvals/`, opened on a section ("all" needs no parameter) */
export const getApprovalsPath = (workspaceSlug: string, section: TApprovalListSection = "all"): string =>
  `/${workspaceSlug}/approvals/${section === "all" ? "" : `?section=${section}`}`;

/** The full-screen Layout / Artwork page of one acceptance */
export const getApprovalDetailPath = (workspaceSlug: string, projectId: string, issueId: string): string =>
  `/${workspaceSlug}/approvals/${projectId}/${issueId}/`;

export const APPROVAL_LIST_VIEWS: readonly TApprovalListView[] = ["cards", "board", "list"];

export type TApprovalsExportFormat = "xlsx" | "csv";

/** The file name of the export, with the day: `approvals-2027-06-09.xlsx` */
export const getApprovalsExportFileName = (today: string, format: TApprovalsExportFormat): string =>
  `approvals-${today || "list"}.${format}`;

/** Saves a file in the browser */
export const downloadBlobFile = (content: BlobPart, fileName: string, mimeType: string): void => {
  const url = URL.createObjectURL(new Blob([content], { type: mimeType }));
  const link = document.createElement("a");
  link.href = url;
  link.download = fileName;
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
};
