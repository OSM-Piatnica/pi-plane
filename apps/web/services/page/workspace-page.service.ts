/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { API_BASE_URL } from "@plane/constants";
import type { TDocumentPayload, TPage, TPageVersion, TWikiProjectPages } from "@plane/types";
import { APIService } from "@/services/api.service";

/**
 * The workspace wiki endpoints (`/api/workspaces/:slug/wiki/`, `docs/wiki.md`): pages without a project. They
 * answer in the shape of the project page endpoints, so the page store reads both.
 */
export class WorkspacePageService extends APIService {
  constructor() {
    super(API_BASE_URL);
  }

  private pagesUrl(workspaceSlug: string, pageId?: string, suffix = ""): string {
    const base = `/api/workspaces/${workspaceSlug}/wiki/pages/`;
    return pageId ? `${base}${pageId}/${suffix}` : base;
  }

  async fetchAll(workspaceSlug: string, archived = false): Promise<TPage[]> {
    return this.get(this.pagesUrl(workspaceSlug), { params: archived ? { archived: true } : {} })
      .then((response) => response?.data)
      .catch((error) => {
        throw error?.response?.data;
      });
  }

  async fetchById(workspaceSlug: string, pageId: string): Promise<TPage> {
    return this.get(this.pagesUrl(workspaceSlug, pageId))
      .then((response) => response?.data)
      .catch((error) => {
        throw error?.response?.data;
      });
  }

  async create(workspaceSlug: string, data: Partial<TPage> & { parent?: string | null }): Promise<TPage> {
    return this.post(this.pagesUrl(workspaceSlug), data)
      .then((response) => response?.data)
      .catch((error) => {
        throw error?.response?.data;
      });
  }

  async update(
    workspaceSlug: string,
    pageId: string,
    data: Partial<TPage> & { parent?: string | null }
  ): Promise<TPage> {
    return this.patch(this.pagesUrl(workspaceSlug, pageId), data)
      .then((response) => response?.data)
      .catch((error) => {
        throw error?.response?.data;
      });
  }

  async remove(workspaceSlug: string, pageId: string): Promise<void> {
    return this.delete(this.pagesUrl(workspaceSlug, pageId))
      .then((response) => response?.data)
      .catch((error) => {
        throw error?.response?.data;
      });
  }

  async updateAccess(workspaceSlug: string, pageId: string, data: Pick<TPage, "access">): Promise<void> {
    return this.post(this.pagesUrl(workspaceSlug, pageId, "access/"), data)
      .then((response) => response?.data)
      .catch((error) => {
        throw error?.response?.data;
      });
  }

  async archive(workspaceSlug: string, pageId: string): Promise<{ archived_at: string }> {
    return this.post(this.pagesUrl(workspaceSlug, pageId, "archive/"))
      .then((response) => response?.data)
      .catch((error) => {
        throw error?.response?.data;
      });
  }

  async restore(workspaceSlug: string, pageId: string): Promise<void> {
    return this.delete(this.pagesUrl(workspaceSlug, pageId, "archive/"))
      .then((response) => response?.data)
      .catch((error) => {
        throw error?.response?.data;
      });
  }

  async lock(workspaceSlug: string, pageId: string): Promise<void> {
    return this.post(this.pagesUrl(workspaceSlug, pageId, "lock/"))
      .then((response) => response?.data)
      .catch((error) => {
        throw error?.response?.data;
      });
  }

  async unlock(workspaceSlug: string, pageId: string): Promise<void> {
    return this.delete(this.pagesUrl(workspaceSlug, pageId, "lock/"))
      .then((response) => response?.data)
      .catch((error) => {
        throw error?.response?.data;
      });
  }

  async fetchDescriptionBinary(workspaceSlug: string, pageId: string): Promise<ArrayBuffer> {
    return this.get(this.pagesUrl(workspaceSlug, pageId, "description/"), {
      headers: { "Content-Type": "application/octet-stream" },
      responseType: "arraybuffer",
    })
      .then((response) => response?.data)
      .catch((error) => {
        throw error?.response?.data;
      });
  }

  async updateDescription(workspaceSlug: string, pageId: string, data: TDocumentPayload): Promise<void> {
    return this.patch(this.pagesUrl(workspaceSlug, pageId, "description/"), data)
      .then((response) => response?.data)
      .catch((error) => {
        throw error;
      });
  }

  async fetchAllVersions(workspaceSlug: string, pageId: string): Promise<TPageVersion[]> {
    return this.get(this.pagesUrl(workspaceSlug, pageId, "versions/"))
      .then((response) => response?.data)
      .catch((error) => {
        throw error?.response?.data;
      });
  }

  async fetchVersionById(workspaceSlug: string, pageId: string, versionId: string): Promise<TPageVersion> {
    return this.get(this.pagesUrl(workspaceSlug, pageId, `versions/${versionId}/`))
      .then((response) => response?.data)
      .catch((error) => {
        throw error?.response?.data;
      });
  }

  /** The project pages the person may open, grouped by project (the "Projects" section of the sidebar) */
  async fetchProjectPages(workspaceSlug: string): Promise<TWikiProjectPages[]> {
    return this.get(`/api/workspaces/${workspaceSlug}/wiki/project-pages/`)
      .then((response) => response?.data)
      .catch((error) => {
        throw error?.response?.data;
      });
  }
}
