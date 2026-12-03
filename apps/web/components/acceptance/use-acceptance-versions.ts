/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import useSWR from "swr";
// plane imports
import { useTranslation } from "@plane/i18n";
import type { TApproval, TApprovalVersionDetail, TApprovalVersionSummary, TDocumentDetail } from "@plane/types";
import { getApprovalRevision, getShownVersion } from "@plane/utils";
import type { TApprovalVersionRow } from "@plane/utils";
// components
import type { TDocumentSource } from "@/components/document-viewer";
// helpers
import { getDocumentVersionSource } from "@/helpers/document-source";
// hooks
import { useApproval } from "@/hooks/store/use-approval";
// services
import { DocumentService } from "@/services/document/document.service";

const documentService = new DocumentService();

type TVersions = {
  latestNumber: number | undefined;
  revision: string;
  documentId: string | undefined;
  documentDetail: TDocumentDetail | undefined;
  versions: TApprovalVersionSummary[] | undefined;
  shownNumber: number | undefined;
  isViewingOlder: boolean;
  olderDetail: TApprovalVersionDetail | undefined;
  /** Picks the version to show; the latest (or none) shows the current workflow. */
  setViewedNumber: (number: number | undefined) => void;
};

/**
 * What the panel reads about the versions of an acceptance: the file of its document (read again when a version is
 * added), the list of versions, and the older version being looked at, with its own workflow and decisions.
 */
export const useAcceptanceVersions = (
  workspaceSlug: string,
  projectId: string,
  issueId: string,
  approval: TApproval | undefined
): TVersions => {
  const store = useApproval();
  const [viewedNumber, setViewedNumber] = useState<number | undefined>(undefined);

  const latestNumber = approval?.current_version ?? undefined;
  const revision = getApprovalRevision(approval);
  const documentId = approval?.document_id ?? undefined;

  const { data: documentDetail } = useSWR<TDocumentDetail>(
    documentId ? `ACCEPTANCE_DOCUMENT_${documentId}_${latestNumber}` : null,
    () => documentService.retrieve(workspaceSlug, projectId, documentId!),
    { revalidateOnFocus: false }
  );
  useSWR(
    approval ? `ACCEPTANCE_VERSIONS_${issueId}_${revision}` : null,
    () => store.fetchVersions(workspaceSlug, projectId, issueId),
    { revalidateOnFocus: false }
  );
  const versions = store.getVersions(issueId);

  const { shownNumber, isViewingOlder } = getShownVersion(viewedNumber, latestNumber);
  useSWR(
    isViewingOlder ? `ACCEPTANCE_VERSION_${issueId}_${shownNumber}_${revision}` : null,
    () => store.fetchVersionDetail(workspaceSlug, projectId, issueId, shownNumber!),
    { revalidateOnFocus: false }
  );
  const olderDetail = isViewingOlder ? store.getVersionDetail(issueId, shownNumber!) : undefined;

  return {
    latestNumber,
    revision,
    documentId,
    documentDetail,
    versions,
    shownNumber,
    isViewingOlder,
    olderDetail,
    setViewedNumber,
  };
};

/** The viewer's source for the file of a version row, with the caption "Version N"; none when it has no file yet. */
export const useVersionSource = (
  workspaceSlug: string,
  projectId: string,
  documentDetail: TDocumentDetail | undefined
) => {
  const { t } = useTranslation();
  return (row: TApprovalVersionRow): TDocumentSource | undefined => {
    if (!documentDetail || row.documentVersionNumber === null || !row.documentId) return undefined;
    return getDocumentVersionSource({
      version: {
        workspaceSlug,
        projectId,
        documentId: row.documentId,
        number: row.documentVersionNumber,
      },
      name: documentDetail.name,
      mimeType: documentDetail.mime_type,
      caption: t("approval.version_number", { number: row.number }),
    });
  };
};
