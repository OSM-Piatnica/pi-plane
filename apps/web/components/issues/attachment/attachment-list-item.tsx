/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * Modified by Okręgowa Spółdzielnia Mleczarska w Piątnicy in 2026.
 * See the LICENSE file for details.
 */

import { useState } from "react";
import { observer } from "mobx-react";

import { useTranslation } from "@plane/i18n";
import {
  DeleteOutline,
  DownloadOutline,
  NewTabOutline,
  MoreHorizontalOutline,
  RefreshOutline,
  ShowOutline,
} from "@makeplane/propel/icons";
import { Tooltip } from "@makeplane/propel/components/tooltip";
import type { TIssueServiceType } from "@plane/types";
import { EIssueServiceType } from "@plane/types";
// ui
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Menu, MenuContent, MenuItem, MenuTrigger } from "@makeplane/propel/components/menu";
import { convertBytesToSize, getFileExtension, getFileURL } from "@plane/utils";
// components
//
import { ButtonAvatars } from "@/components/dropdowns/member/avatar";
import { getFileIcon } from "@/components/icons";
// helpers
// hooks
import { useIssueDetail } from "@/hooks/store/use-issue-detail";
import { useMember } from "@/hooks/store/use-member";
import { usePlatformOS } from "@/hooks/use-platform-os";
import { useLocalizedDates } from "@/hooks/use-localized-dates";
import { isAttachmentPreviewable } from "./attachment-document-source";
import { AttachmentPreview } from "./attachment-preview";
import { SharePointBadge } from "./sharepoint/sharepoint-badge";
import { useSharePointAttachmentMenu } from "./sharepoint/use-sharepoint-attachment-menu";

type TIssueAttachmentsListItem = {
  attachmentId: string;
  disabled?: boolean;
  issueServiceType?: TIssueServiceType;
  /** Where the work item is; SharePoint attachments need it to open their document. */
  workspaceSlug?: string;
  projectId?: string;
};

export const IssueAttachmentsListItem = observer(function IssueAttachmentsListItem(props: TIssueAttachmentsListItem) {
  const { t } = useTranslation();
  const { formatDate } = useLocalizedDates();
  // props
  const { attachmentId, disabled, issueServiceType = EIssueServiceType.ISSUES, workspaceSlug, projectId } = props;
  // store hooks
  const { getUserDetails } = useMember();
  const {
    attachment: { getAttachmentById },
    toggleDeleteAttachmentModal,
  } = useIssueDetail(issueServiceType);
  // derived values
  const attachment = attachmentId ? getAttachmentById(attachmentId) : undefined;
  const fileName = attachment?.attributes.name ?? "";
  const fileExtension = getFileExtension(fileName);
  const fileIcon = getFileIcon(fileExtension, 18);
  const fileURL = getFileURL(attachment?.asset_url ?? "");
  // hooks
  const { isMobile } = usePlatformOS();
  // state
  const [isPreviewOpen, setIsPreviewOpen] = useState(false);
  const sharePoint = useSharePointAttachmentMenu(attachment, { workspaceSlug, projectId }, issueServiceType);

  if (!attachment) return <></>;

  const canPreview = isAttachmentPreviewable(attachment);
  const download = () => window.open(fileURL, "_blank", "noopener,noreferrer");

  return (
    <>
      {isPreviewOpen && (
        <AttachmentPreview
          attachment={attachment}
          workspaceSlug={workspaceSlug}
          projectId={projectId}
          issueServiceType={issueServiceType}
          onClose={() => setIsPreviewOpen(false)}
        />
      )}
      <button
        type="button"
        onClick={(e) => {
          e.preventDefault();
          e.stopPropagation();
          // PDFs and images open in the viewer; other files download as before.
          if (canPreview) setIsPreviewOpen(true);
          else download();
        }}
      >
        <div className="group flex h-11 items-center justify-between gap-3 px-3 hover:bg-surface-2">
          <div className="flex items-center gap-3 truncate text-13">
            <div className="flex items-center gap-3">{fileIcon}</div>
            <Tooltip label={fileName} layout="stacked" disabled={isMobile}>
              <p className="truncate font-medium text-secondary">{fileName}</p>
            </Tooltip>
            {sharePoint.isSharePoint && <SharePointBadge attachment={attachment} />}
            <span className="flex size-1.5 rounded-full bg-layer-1" />
            <span className="shrink-0 text-placeholder">{convertBytesToSize(attachment.attributes.size)}</span>
          </div>

          <div className="flex items-center gap-3">
            {attachment?.created_by && (
              <>
                <Tooltip
                  label={t("date_phrases.uploaded_on", {
                    name: getUserDetails(attachment?.created_by)?.display_name ?? "",
                    date: formatDate(attachment.updated_at),
                  })}
                  layout="stacked"
                  disabled={isMobile}
                >
                  <div className="flex items-center justify-center">
                    <ButtonAvatars showTooltip userIds={attachment?.created_by} />
                  </div>
                </Tooltip>
              </>
            )}

            {/* The whole row is a button that opens the attachment, so the menu's own
                activation must not reach it. */}
            <div
              role="presentation"
              onClick={(e) => {
                e.preventDefault();
                e.stopPropagation();
              }}
              onKeyDown={(e) => {
                if (e.key === "Enter" || e.key === " ") e.stopPropagation();
              }}
            >
              <Menu>
                {/* Icon-only trigger, so it needs an explicit accessible name. */}
                <MenuTrigger
                  render={
                    <IconButton
                      variant="ghost"
                      size="sm"
                      aria-label={t("aria_labels.common.more_actions")}
                      icon={<Icon icon={MoreHorizontalOutline} />}
                    />
                  }
                />
                <MenuContent side="bottom" align="end">
                  {canPreview && (
                    <MenuItem
                      icon={<Icon icon={ShowOutline} />}
                      label={t("document_viewer.preview")}
                      onClick={() => setIsPreviewOpen(true)}
                    />
                  )}
                  <MenuItem
                    icon={<Icon icon={DownloadOutline} />}
                    label={t("document_viewer.download")}
                    onClick={download}
                  />
                  {sharePoint.canOpenInSharePoint && (
                    <MenuItem
                      icon={<Icon icon={NewTabOutline} />}
                      label={t("sharepoint_attachments.open_in_sharepoint")}
                      onClick={sharePoint.openInSharePoint}
                    />
                  )}
                  {!disabled && sharePoint.canTakeOverChanges && (
                    <MenuItem
                      icon={<Icon icon={RefreshOutline} />}
                      label={t("sharepoint_attachments.take_over_changes")}
                      disabled={sharePoint.isUpdating}
                      onClick={() => void sharePoint.takeOverChanges()}
                    />
                  )}
                  {!disabled && (
                    <MenuItem
                      icon={<Icon icon={DeleteOutline} />}
                      label={t("common.actions.delete")}
                      onClick={() => {
                        toggleDeleteAttachmentModal(attachmentId);
                      }}
                    />
                  )}
                </MenuContent>
              </Menu>
            </div>
          </div>
        </div>
      </button>
    </>
  );
});
