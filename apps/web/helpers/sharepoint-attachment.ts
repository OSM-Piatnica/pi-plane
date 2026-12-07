/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { TDocumentVersionRef, TIssueAttachment } from "@plane/types";
import type { TAnnotatedVersion } from "@/components/document-annotations/document-version-viewer";
import { getApprovalErrorMessage } from "@/helpers/approval-error";
import type { TDocumentUploadApi } from "@/helpers/document-upload";
import { getDocumentVersionSource } from "@/helpers/document-source";
import { isPreviewable } from "@/components/document-viewer/helpers";
import type { DocumentAttachmentService } from "@/services/document/document-attachment.service";

/** SharePoint files as work item attachments (B5, docs/document-store.md). Pure helpers; the server decides. */

export const isSharePointAttachment = (attachment: TIssueAttachment): boolean => attachment.source === "sharepoint";

export type TBreadcrumb = { name: string; path: string };

/** The folders from the library's root to `path`, the root first (named `rootName`, with the empty path). */
export const getBreadcrumbs = (path: string, rootName: string): TBreadcrumb[] => {
  const parts = path.split("/").filter(Boolean);
  const crumbs: TBreadcrumb[] = [{ name: rootName, path: "" }];
  parts.forEach((part, index) => crumbs.push({ name: part, path: parts.slice(0, index + 1).join("/") }));
  return crumbs;
};

/** A quick look at a pasted address, to tell the person early; the API checks it against the library for real. */
export const looksLikeSharePointAddress = (value: string): boolean => {
  try {
    const url = new URL(value.trim());
    return url.protocol === "https:" && url.hostname.toLowerCase().endsWith(".sharepoint.com");
  } catch {
    return false;
  }
};

// Codes of the attachment endpoints that have a sentence each under `sharepoint_attachments.errors`
const ERROR_CODES = new Set([
  "sharepoint_unavailable",
  "invalid_path",
  "invalid_url",
  "outside_library",
  "url_unavailable",
  "sharing_link",
  "not_a_file",
  "file_missing",
  "already_attached",
  "checksum_mismatch",
  "document_missing",
]);

type TTranslate = (key: string, params?: Record<string, unknown>) => string;

/** One sentence for a failed SharePoint attachment request: translated where the code is known. */
export const getSharePointAttachmentErrorMessage = (error: unknown, fallback: string, t: TTranslate): string => {
  const code = (error as { error_code?: unknown } | undefined | null)?.error_code;
  if (typeof code === "string" && ERROR_CODES.has(code)) {
    const key = `sharepoint_attachments.errors.${code}`;
    const message = t(key);
    // the translation store echoes the key back when it has no entry
    if (message !== key) return message;
  }
  return getApprovalErrorMessage(error, fallback, t);
};

/** The uploader's two calls for "Upload to SharePoint" on a work item: finishing attaches the file and answers it. */
export const createAttachmentUploadApi = (
  service: Pick<DocumentAttachmentService, "beginUpload" | "finishAttachment">,
  issueId: string
): TDocumentUploadApi<TIssueAttachment> => ({
  beginUpload: (workspaceSlug, projectId, data) => service.beginUpload(workspaceSlug, projectId, data),
  finishUpload: (workspaceSlug, projectId, uploadToken, sha256) =>
    service.finishAttachment(workspaceSlug, projectId, issueId, uploadToken, sha256),
});

type TProject = { workspaceSlug: string; projectId: string };

/**
 * The version of the document a SharePoint attachment shows, for the document API: always the latest one, which is the
 * only one that takes remarks (C3). Undefined for a native attachment and for one whose document is gone.
 */
export const getAttachmentVersionRef = (
  attachment: TIssueAttachment,
  project: TProject
): TDocumentVersionRef | undefined => {
  if (!isSharePointAttachment(attachment) || !attachment.document_id || !attachment.document_version) return undefined;
  return {
    workspaceSlug: project.workspaceSlug,
    projectId: project.projectId,
    documentId: attachment.document_id,
    number: attachment.document_version,
    isLatest: true,
  };
};

/** A SharePoint attachment as a version the viewer opens with remarks (C3); the download goes through the store. */
export const attachmentToAnnotatedVersion = (
  attachment: TIssueAttachment,
  project: TProject,
  caption?: string
): TAnnotatedVersion | undefined => {
  const version = getAttachmentVersionRef(attachment, project);
  if (!version) return undefined;
  return {
    version,
    source: getDocumentVersionSource({
      version,
      name: attachment.attributes.name,
      mimeType: attachment.attributes.type ?? "",
      caption,
    }),
  };
};

export const isSharePointAttachmentPreviewable = (attachment: TIssueAttachment): boolean =>
  isSharePointAttachment(attachment) && isPreviewable(attachment.attributes.type, attachment.attributes.name);
