/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

// plane imports
import { API_BASE_URL } from "@plane/constants";
import type {
  TDocumentAttachmentLink,
  TDocumentAttachmentTarget,
  TDocumentBrowse,
  TDocumentUploadBegin,
  TDocumentUploadRequest,
  TIssueAttachment,
} from "@plane/types";
// services
import { APIService } from "@/services/api.service";

/**
 * SharePoint files as work item attachments (B5, docs/document-store.md): whether the actions are offered, browsing the
 * project's library, linking a file that is already there, and finishing an upload as an attachment. Errors are
 * `{error, error_code}`.
 */
export class DocumentAttachmentService extends APIService {
  constructor() {
    super(API_BASE_URL);
  }

  private url(workspaceSlug: string, projectId: string, issueId: string, suffix = ""): string {
    return `/api/workspaces/${workspaceSlug}/projects/${projectId}/issues/${issueId}/document-attachments/${suffix}`;
  }

  async getTarget(workspaceSlug: string, projectId: string, issueId: string): Promise<TDocumentAttachmentTarget> {
    return this.get(this.url(workspaceSlug, projectId, issueId, "target/"))
      .then((response) => response?.data)
      .catch((error) => {
        throw error?.response?.data;
      });
  }

  async browse(workspaceSlug: string, projectId: string, issueId: string, path: string): Promise<TDocumentBrowse> {
    return this.get(this.url(workspaceSlug, projectId, issueId, "browse/"), { params: { path } })
      .then((response) => response?.data)
      .catch((error) => {
        throw error?.response?.data;
      });
  }

  async link(
    workspaceSlug: string,
    projectId: string,
    issueId: string,
    data: TDocumentAttachmentLink
  ): Promise<TIssueAttachment> {
    return this.post(this.url(workspaceSlug, projectId, issueId, "link/"), data)
      .then((response) => response?.data)
      .catch((error) => {
        throw error?.response?.data;
      });
  }

  /** Finishes an upload that went to SharePoint: the API records the document and attaches it to the work item. */
  async finishAttachment(
    workspaceSlug: string,
    projectId: string,
    issueId: string,
    uploadToken: string,
    sha256: string
  ): Promise<TIssueAttachment> {
    return this.post(this.url(workspaceSlug, projectId, issueId), { upload_token: uploadToken, sha256 })
      .then((response) => response?.data)
      .catch((error) => {
        throw error?.response?.data;
      });
  }

  /** Begins the upload of a new SharePoint file of the work item; the API refuses when it would not go to SharePoint. */
  async beginUpload(
    workspaceSlug: string,
    projectId: string,
    data: TDocumentUploadRequest
  ): Promise<TDocumentUploadBegin> {
    return this.post(`/api/workspaces/${workspaceSlug}/projects/${projectId}/documents/uploads/`, {
      ...data,
      provider: "sharepoint",
    })
      .then((response) => response?.data)
      .catch((error) => {
        throw error?.response?.data;
      });
  }
}
