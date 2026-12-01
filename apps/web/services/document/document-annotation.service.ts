/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

// plane imports
import { API_BASE_URL } from "@plane/constants";
import type { TDocumentAnnotation, TDocumentAnnotationCreate, TDocumentVersionRef } from "@plane/types";
// services
import { APIService } from "@/services/api.service";

/** Remarks on a document version (C3, docs/annotations.md). */
export class DocumentAnnotationService extends APIService {
  constructor() {
    super(API_BASE_URL);
  }

  private url(version: TDocumentVersionRef, suffix = ""): string {
    const { workspaceSlug, projectId, documentId, number } = version;
    return `/api/workspaces/${workspaceSlug}/projects/${projectId}/documents/${documentId}/versions/${number}/annotations/${suffix}`;
  }

  async list(version: TDocumentVersionRef): Promise<TDocumentAnnotation[]> {
    return this.get(this.url(version))
      .then((response) => response?.data)
      .catch((error) => {
        throw error?.response?.data;
      });
  }

  async create(
    version: TDocumentVersionRef,
    data: TDocumentAnnotationCreate | { parent: string; body: string }
  ): Promise<TDocumentAnnotation> {
    return this.post(this.url(version), data)
      .then((response) => response?.data)
      .catch((error) => {
        throw error?.response?.data;
      });
  }

  async edit(version: TDocumentVersionRef, annotationId: string, body: string): Promise<TDocumentAnnotation> {
    return this.patch(this.url(version, `${annotationId}/`), { body })
      .then((response) => response?.data)
      .catch((error) => {
        throw error?.response?.data;
      });
  }

  async setResolved(
    version: TDocumentVersionRef,
    annotationId: string,
    resolved: boolean
  ): Promise<TDocumentAnnotation> {
    return this.post(this.url(version, `${annotationId}/${resolved ? "resolve" : "reopen"}/`))
      .then((response) => response?.data)
      .catch((error) => {
        throw error?.response?.data;
      });
  }

  async remove(version: TDocumentVersionRef, annotationId: string): Promise<void> {
    return this.delete(this.url(version, `${annotationId}/`))
      .then(() => undefined)
      .catch((error) => {
        throw error?.response?.data;
      });
  }
}
