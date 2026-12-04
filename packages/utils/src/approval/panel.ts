/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { TApproval, TApprovalVersionDetail } from "@plane/types";
import type { TApprovalStepRow, TApprovalVersionRow } from "./display";
import { rowsOfCurrentSteps, rowsOfVersion } from "./display";

/** Changes whenever what the acceptance shows changes (status, version, decisions); keys the version fetches. */
export const getApprovalRevision = (approval: TApproval | undefined): string =>
  approval ? `${approval.status}:${approval.current_version}:${approval.latest_version?.decision_count ?? 0}` : "none";

/**
 * The version the panel shows: the one picked, or the latest. An older one has its own workflow and decisions.
 */
export const getShownVersion = (
  viewedNumber: number | undefined,
  latestNumber: number | undefined
): { shownNumber: number | undefined; isViewingOlder: boolean } => {
  const shownNumber = viewedNumber ?? latestNumber;
  const isViewingOlder = shownNumber !== undefined && latestNumber !== undefined && shownNumber < latestNumber;
  return { shownNumber, isViewingOlder };
};

/** The rows of the steps list: the current workflow, or an older version as it was (none while that loads). */
export const getPanelStepRows = (
  approval: Pick<TApproval, "steps">,
  isViewingOlder: boolean,
  olderDetail: TApprovalVersionDetail | undefined
): TApprovalStepRow[] => {
  if (!isViewingOlder) return rowsOfCurrentSteps(approval.steps);
  return olderDetail ? rowsOfVersion(olderDetail) : [];
};

export type TAcceptanceControls = {
  showConfigure: boolean;
  showProgress: boolean;
  showUpload: boolean;
  /** "Add version" is the main action while the acceptance waits for a version. */
  uploadIsPrimary: boolean;
  showApprove: boolean;
  showRequestCorrections: boolean;
};

/** Which buttons the panel shows: what the person may do, and nothing at all when the work item cannot be edited. */
export const getAcceptanceControls = (params: {
  approval: Pick<TApproval, "status" | "can_configure" | "can_request_corrections">;
  disabled: boolean;
  canUpload: boolean;
  availableStepCount: number;
}): TAcceptanceControls => {
  const { approval, disabled, canUpload, availableStepCount } = params;
  const isPaused = approval.status === "corrections_requested";
  return {
    showConfigure: approval.can_configure && !disabled,
    showProgress: approval.status !== "preparation",
    showUpload: approval.can_configure && !disabled && canUpload,
    uploadIsPrimary: approval.status === "preparation" || isPaused,
    showApprove: !disabled && availableStepCount > 0 && !isPaused,
    showRequestCorrections: approval.can_request_corrections && !disabled,
  };
};

/** The version whose open remarks count as the reason of a request for corrections: the file version of the latest. */
export const getRemarkTarget = (
  approval: Pick<TApproval, "latest_version">
): { documentId: string; number: number } | undefined => {
  const version = approval.latest_version;
  if (!version?.document_id || version.document_version_number === null) return undefined;
  return { documentId: version.document_id, number: version.document_version_number };
};

/** The banner colour of a status; the status without a banner (`in_approval`) has none. */
export const getBannerTone = (status: TApproval["status"]): "danger" | "success" | "neutral" | undefined => {
  if (status === "in_approval") return undefined;
  if (status === "corrections_requested") return "danger";
  if (status === "approved") return "success";
  return "neutral";
};

/** The other versions to compare the opened one with: those that have a file to show. */
export const getCompareList = <TSource, TRef>(
  rows: TApprovalVersionRow[],
  openNumber: number | undefined,
  getSource: (row: TApprovalVersionRow) => TSource | undefined,
  toRef: (row: TApprovalVersionRow) => TRef
): { source: TSource; version: TRef }[] =>
  rows
    .filter((row) => row.number !== openNumber)
    .flatMap((row) => {
      const source = getSource(row);
      return source ? [{ source, version: toRef(row) }] : [];
    });
