/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

// plane imports
import { API_BASE_URL } from "@plane/constants";
import type {
  TDocument,
  TDocumentDetail,
  TDocumentUploadBegin,
  TDocumentUploadRequest,
  TDocumentUploadResult,
} from "@plane/types";
// services
import { APIService } from "@/services/api.service";

/** Documents of the document store (B3, docs/document-store.md). Errors are `{error, error_code}`. */
export class DocumentService extends APIService {
  constructor() {
    super(API_BASE_URL);
  }

  private url(workspaceSlug: string, projectId: string, suffix = ""): string {
    return `/api/workspaces/${workspaceSlug}/projects/${projectId}/documents/${suffix}`;
  }

  async list(workspaceSlug: string, projectId: string, issueId?: string): Promise<TDocument[]> {
    return this.get(this.url(workspaceSlug, projectId), { params: issueId ? { issue_id: issueId } : undefined })
      .then((response) => response?.data)
      .catch((error) => {
        throw error?.response?.data;
      });
  }

  async retrieve(workspaceSlug: string, projectId: string, documentId: string): Promise<TDocumentDetail> {
    return this.get(this.url(workspaceSlug, projectId, `${documentId}/`))
      .then((response) => response?.data)
      .catch((error) => {
        throw error?.response?.data;
      });
  }

  /** Records the file as it now is in SharePoint as a new version (it was changed there directly). */
  async adopt(workspaceSlug: string, projectId: string, documentId: string): Promise<TDocumentUploadResult> {
    return this.post(this.url(workspaceSlug, projectId, `${documentId}/adopt/`), {})
      .then((response) => response?.data)
      .catch((error) => {
        throw error?.response?.data;
      });
  }

  async beginUpload(
    workspaceSlug: string,
    projectId: string,
    data: TDocumentUploadRequest
  ): Promise<TDocumentUploadBegin> {
    return this.post(this.url(workspaceSlug, projectId, "uploads/"), data)
      .then((response) => response?.data)
      .catch((error) => {
        throw error?.response?.data;
      });
  }

  async finishUpload(
    workspaceSlug: string,
    projectId: string,
    uploadToken: string,
    sha256: string
  ): Promise<TDocumentUploadResult> {
    return this.post(this.url(workspaceSlug, projectId, "uploads/finish/"), {
      upload_token: uploadToken,
      sha256,
    })
      .then((response) => response?.data)
      .catch((error) => {
        throw error?.response?.data;
      });
  }
}
