/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useCallback, useState } from "react";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import type { TIssueAttachment, TIssueServiceType } from "@plane/types";
import { EIssueServiceType } from "@plane/types";
// helpers
import { getSharePointAttachmentErrorMessage, isSharePointAttachment } from "@/helpers/sharepoint-attachment";
// hooks
import { useIssueDetail } from "@/hooks/store/use-issue-detail";
// services
import { DocumentService } from "@/services/document/document.service";

const documentService = new DocumentService();

type TProject = { workspaceSlug?: string; projectId?: string };

/**
 * What the row menu of a SharePoint attachment can do besides what every attachment can: open the file in SharePoint, and
 * take over a change somebody made to the file there (recording it as a new version of the document).
 */
export const useSharePointAttachmentMenu = (
  attachment: TIssueAttachment | undefined,
  project: TProject,
  issueServiceType: TIssueServiceType = EIssueServiceType.ISSUES
) => {
  const { t } = useTranslation();
  const {
    attachment: { fetchAttachments },
  } = useIssueDetail(issueServiceType);
  const [isUpdating, setIsUpdating] = useState(false);
  const { workspaceSlug, projectId } = project;
  const documentId = attachment?.document_id;
  const issueId = attachment?.issue_id;
  const isSharePoint = !!attachment && isSharePointAttachment(attachment);
  const webUrl = attachment?.web_url ?? "";

  const openInSharePoint = useCallback(() => {
    if (webUrl) window.open(webUrl, "_blank", "noopener,noreferrer");
  }, [webUrl]);

  const takeOverChanges = useCallback(async () => {
    if (!workspaceSlug || !projectId || !documentId || !issueId) return;
    setIsUpdating(true);
    try {
      const result = await documentService.adopt(workspaceSlug, projectId, documentId);
      await fetchAttachments(workspaceSlug, projectId, issueId);
      setToast({
        type: "success",
        title: t("sharepoint_attachments.updated_title"),
        message: t("sharepoint_attachments.updated_message", { number: result.version.number }),
      });
    } catch (error) {
      const code = (error as { error_code?: string } | undefined)?.error_code;
      setToast({
        type: code === "nothing_to_adopt" ? "info" : "error",
        title: code === "nothing_to_adopt" ? t("sharepoint_attachments.no_changes_title") : t("toast.error"),
        message:
          code === "nothing_to_adopt"
            ? t("sharepoint_attachments.no_changes_message")
            : getSharePointAttachmentErrorMessage(error, t("sharepoint_attachments.update_error"), t),
      });
    } finally {
      setIsUpdating(false);
    }
  }, [workspaceSlug, projectId, documentId, issueId, fetchAttachments, t]);

  return {
    isSharePoint,
    canOpenInSharePoint: isSharePoint && webUrl !== "",
    canTakeOverChanges: isSharePoint && !!documentId && !!workspaceSlug && !!projectId,
    isUpdating,
    openInSharePoint,
    takeOverChanges,
  };
};
