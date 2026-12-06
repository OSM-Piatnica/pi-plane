/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { useTranslation } from "@plane/i18n";
import type { TIssueAttachment, TIssueServiceType } from "@plane/types";
import { EIssueServiceType } from "@plane/types";
// components
import { DocumentVersionViewer } from "@/components/document-annotations";
import { DocumentViewerModal } from "@/components/document-viewer";
import type { TDocumentSource } from "@/components/document-viewer";
// helpers
import {
  attachmentToAnnotatedVersion,
  isSharePointAttachment,
  isSharePointAttachmentPreviewable,
} from "@/helpers/sharepoint-attachment";
// hooks
import { useIssueDetail } from "@/hooks/store/use-issue-detail";
import { useLocalizedDates } from "@/hooks/use-localized-dates";
import { useMember } from "@/hooks/store/use-member";
// local imports
import { attachmentToDocumentSource, isAttachmentPreviewable } from "./attachment-document-source";

type Props = {
  attachment: TIssueAttachment;
  workspaceSlug?: string;
  projectId?: string;
  issueServiceType?: TIssueServiceType;
  onClose: () => void;
};

/**
 * The viewer of C2 for one attachment. A native file opens from the attachment's own address, as before. A SharePoint
 * file (B5) opens as a version of its document: PDFs with remarks (C3, on the latest version, which is the one the
 * attachment shows), images and other files in the plain viewer; the bytes come through the document store.
 */
export const AttachmentPreview = observer(function AttachmentPreview(props: Props) {
  const { attachment, workspaceSlug, projectId, issueServiceType = EIssueServiceType.ISSUES, onClose } = props;
  const { t } = useTranslation();
  const { formatDate } = useLocalizedDates();
  const { getUserDetails } = useMember();
  const {
    attachment: { getAttachmentById, getAttachmentsByIssueId },
  } = useIssueDetail(issueServiceType);

  const caption = (item: TIssueAttachment) =>
    t("date_phrases.uploaded_on", {
      name: getUserDetails(item.created_by)?.display_name ?? "",
      date: formatDate(item.updated_at),
    });
  const siblings = (getAttachmentsByIssueId(attachment.issue_id) ?? [])
    .map((id) => getAttachmentById(id))
    .filter((item): item is TIssueAttachment => !!item);
  const project = workspaceSlug && projectId ? { workspaceSlug, projectId } : undefined;

  const current = project ? attachmentToAnnotatedVersion(attachment, project, caption(attachment)) : undefined;
  if (project && current) {
    const compareWith = siblings
      .filter((item) => item.id !== attachment.id && isSharePointAttachmentPreviewable(item))
      .map((item) => attachmentToAnnotatedVersion(item, project, caption(item)))
      .filter((item): item is NonNullable<typeof item> => !!item);
    return <DocumentVersionViewer isOpen onClose={onClose} current={current} compareWith={compareWith} />;
  }
  // a SharePoint attachment without its document (it was removed) has nothing to open
  if (isSharePointAttachment(attachment)) return null;

  const toSource = (item: TIssueAttachment): TDocumentSource | undefined => {
    const source = attachmentToDocumentSource(item);
    return source ? { ...source, caption: caption(item) } : undefined;
  };
  const source = toSource(attachment);
  if (!source) return null;
  // The other previewable files of the same work item can be compared with this one.
  const compareCandidates = siblings
    .filter((item) => isAttachmentPreviewable(item) && !isSharePointAttachment(item))
    .map(toSource)
    .filter((item): item is TDocumentSource => !!item);
  return <DocumentViewerModal isOpen onClose={onClose} source={source} compareCandidates={compareCandidates} />;
});
