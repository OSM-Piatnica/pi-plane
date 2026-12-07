/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useMemo, useState } from "react";
import { observer } from "mobx-react";
import { Button } from "@makeplane/propel/components/button";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import type { TIssueAttachment, TIssueServiceType } from "@plane/types";
import { EIssueServiceType } from "@plane/types";
// components
import { DocumentUploadButton } from "@/components/document-upload/document-upload-button";
// helpers
import { createAttachmentUploadApi } from "@/helpers/sharepoint-attachment";
// hooks
import { useIssueDetail } from "@/hooks/store/use-issue-detail";
// local imports
import { SharePointLinkModal } from "./sharepoint-link-modal";
import { documentAttachmentService, useSharePointTarget } from "./use-sharepoint-target";

type Props = {
  workspaceSlug: string;
  projectId: string;
  issueId: string;
  disabled?: boolean;
  issueServiceType?: TIssueServiceType;
};

/**
 * "Upload to SharePoint" and "Link SharePoint file", next to the native attachments of a work item (B5). Shown only
 * to people who may add attachments and may use documents (admins and members), and only when the API says SharePoint
 * is set up and the project has a library; otherwise nothing is shown and native attachments work as before.
 */
export const SharePointAttachmentActions = observer(function SharePointAttachmentActions(props: Props) {
  const { workspaceSlug, projectId, issueId, disabled = false, issueServiceType = EIssueServiceType.ISSUES } = props;
  const { t } = useTranslation();
  const [isLinkOpen, setIsLinkOpen] = useState(false);
  const target = useSharePointTarget(workspaceSlug, projectId, issueId);
  const {
    attachment: { addCreatedAttachment },
    fetchActivities,
    setLastWidgetAction,
  } = useIssueDetail(issueServiceType);
  const api = useMemo(() => createAttachmentUploadApi(documentAttachmentService, issueId), [issueId]);

  if (disabled || !target?.available || !target.library) return null;

  const handleAdded = (attachment: TIssueAttachment, kind: "uploaded" | "linked") => {
    addCreatedAttachment(issueId, attachment);
    void fetchActivities(workspaceSlug, projectId, issueId);
    setLastWidgetAction("attachments");
    setToast({
      type: "success",
      title: t(`sharepoint_attachments.${kind}_title`),
      message: t(`sharepoint_attachments.${kind}_message`),
    });
  };

  return (
    <div className="flex flex-wrap items-center gap-2 px-3 pb-2">
      <DocumentUploadButton<TIssueAttachment>
        workspaceSlug={workspaceSlug}
        projectId={projectId}
        target={{ issueId }}
        api={api}
        label={t("sharepoint_attachments.upload")}
        onUploaded={(attachment) => handleAdded(attachment, "uploaded")}
      />
      <Button
        size="md"
        stretch="auto"
        variant="secondary"
        label={t("sharepoint_attachments.link")}
        onClick={() => setIsLinkOpen(true)}
      />
      {isLinkOpen && (
        <SharePointLinkModal
          workspaceSlug={workspaceSlug}
          projectId={projectId}
          issueId={issueId}
          library={target.library}
          onClose={() => setIsLinkOpen(false)}
          onLinked={(attachment) => handleAdded(attachment, "linked")}
        />
      )}
    </div>
  );
});
