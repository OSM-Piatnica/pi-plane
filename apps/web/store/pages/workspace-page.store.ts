/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { set, unset } from "lodash-es";
import { action, computed, makeObservable, observable, reaction, runInAction } from "mobx";
import { computedFn } from "mobx-utils";
import type { TPage, TWikiProjectPages, TWikiTreeNode } from "@plane/types";
import { buildWikiTree } from "@plane/utils";
import { WorkspacePageService } from "@/services/page";
import type { RootStore } from "@/store/root.store";
import { WorkspacePage } from "./workspace-page";
import type { TWorkspacePage } from "./workspace-page";

type TLoader = "init-loader" | "mutation-loader" | undefined;

type TWikiPagePayload = TPage & { parent?: string | null; sort_order?: number };

export interface IWorkspacePageStore {
  // observables
  loader: TLoader;
  data: Record<string, TWorkspacePage>; // pageId => page
  archivedPageIds: string[];
  projectPages: TWikiProjectPages[];
  isListLoaded: boolean;
  isProjectPagesLoaded: boolean;
  // computed
  tree: TWikiTreeNode<TWorkspacePage & { id: string }>[];
  // helpers
  getPageById: (pageId: string) => TWorkspacePage | undefined;
  getChildIds: (pageId: string) => string[];
  // actions
  fetchPagesList: (workspaceSlug: string) => Promise<void>;
  fetchArchivedPages: (workspaceSlug: string) => Promise<void>;
  fetchPageDetails: (workspaceSlug: string, pageId: string) => Promise<TPage | undefined>;
  fetchProjectPages: (workspaceSlug: string) => Promise<void>;
  createPage: (pageData: Partial<TPage> & { parent?: string | null }) => Promise<TPage | undefined>;
  removePage: (params: { pageId: string; shouldSync?: boolean }) => Promise<void>;
}

/**
 * The pages of the workspace wiki (`docs/wiki.md`) and the project pages the person may open. A separate store
 * from the project pages, because a workspace page has no project: the list is the whole workspace's, and the
 * tree is built from it.
 */
export class WorkspacePageStore implements IWorkspacePageStore {
  loader: TLoader = "init-loader";
  data: Record<string, TWorkspacePage> = {};
  archivedPageIds: string[] = [];
  projectPages: TWikiProjectPages[] = [];
  isListLoaded = false;
  isProjectPagesLoaded = false;
  service: WorkspacePageService;
  rootStore: RootStore;

  constructor(private store: RootStore) {
    makeObservable(this, {
      loader: observable.ref,
      data: observable,
      archivedPageIds: observable,
      projectPages: observable.ref,
      isListLoaded: observable.ref,
      isProjectPagesLoaded: observable.ref,
      tree: computed,
      fetchPagesList: action,
      fetchArchivedPages: action,
      fetchPageDetails: action,
      fetchProjectPages: action,
      createPage: action,
      removePage: action,
    });
    this.rootStore = store;
    this.service = new WorkspacePageService();
  }

  /** the live (not archived) pages as a tree */
  get tree() {
    const pages = Object.values(this.data).filter((page): page is TWorkspacePage & { id: string } => {
      // a page made private by someone else leaves the tree at once, before the list is fetched again
      return !!page.id && !page.archived_at && page.canCurrentUserAccessPage;
    });
    return buildWikiTree(pages);
  }

  getPageById = computedFn((pageId: string) => this.data?.[pageId] || undefined);

  getChildIds = computedFn((pageId: string) =>
    Object.values(this.data)
      .filter((page) => page.parent === pageId && !page.archived_at && page.canCurrentUserAccessPage && page.id)
      .map((page) => page.id as string)
  );

  private upsert = (payload: TWikiPagePayload) => {
    if (!payload?.id) return;
    const existing = this.data[payload.id];
    if (existing) {
      // keep the name the person is typing: a refetch must not overwrite it
      const { name: _name, ...rest } = payload;
      existing.mutateProperties(rest, false);
      existing.parent = payload.parent ?? null;
      existing.sort_order = payload.sort_order;
    } else {
      const created = new WorkspacePage(this.store, payload);
      // archiving and restoring act on the subpages too (the API cascades), so the list is fetched again after either
      created.disposers.push(
        reaction(
          () => created.archived_at,
          () => {
            const slug = this.store.router.workspaceSlug?.toString();
            if (!slug) return;
            void this.fetchPagesList(slug).catch(() => {});
            void this.fetchArchivedPages(slug).catch(() => {});
          },
          { delay: 500 }
        )
      );
      set(this.data, [payload.id], created);
    }
  };

  fetchPagesList = async (workspaceSlug: string) => {
    if (!workspaceSlug) return;
    runInAction(() => {
      this.loader = this.isListLoaded ? "mutation-loader" : "init-loader";
    });
    try {
      const pages = (await this.service.fetchAll(workspaceSlug)) as TWikiPagePayload[];
      runInAction(() => {
        const liveIds = new Set(pages.map((page) => page.id));
        // pages that are no longer listed (archived, deleted, made private by someone else) leave the tree
        for (const [id, page] of Object.entries(this.data)) {
          if (!liveIds.has(id) && !page.archived_at) unset(this.data, [id]);
        }
        pages.forEach(this.upsert);
        this.isListLoaded = true;
      });
    } finally {
      runInAction(() => {
        this.loader = undefined;
      });
    }
  };

  fetchArchivedPages = async (workspaceSlug: string) => {
    if (!workspaceSlug) return;
    const pages = (await this.service.fetchAll(workspaceSlug, true)) as TWikiPagePayload[];
    runInAction(() => {
      pages.forEach(this.upsert);
      this.archivedPageIds = pages.map((page) => page.id as string);
    });
  };

  fetchPageDetails = async (workspaceSlug: string, pageId: string) => {
    if (!workspaceSlug || !pageId) return undefined;
    const page = (await this.service.fetchById(workspaceSlug, pageId)) as TWikiPagePayload;
    runInAction(() => this.upsert(page));
    return page;
  };

  fetchProjectPages = async (workspaceSlug: string) => {
    if (!workspaceSlug) return;
    const groups = await this.service.fetchProjectPages(workspaceSlug);
    runInAction(() => {
      this.projectPages = groups;
      this.isProjectPagesLoaded = true;
    });
  };

  createPage = async (pageData: Partial<TPage> & { parent?: string | null }) => {
    const workspaceSlug = this.store.router.workspaceSlug?.toString();
    if (!workspaceSlug) return undefined;
    const page = (await this.service.create(workspaceSlug, pageData)) as TWikiPagePayload;
    runInAction(() => this.upsert(page));
    return page;
  };

  removePage = async ({ pageId }: { pageId: string; shouldSync?: boolean }) => {
    const workspaceSlug = this.store.router.workspaceSlug?.toString();
    if (!workspaceSlug || !pageId) return;
    await this.service.remove(workspaceSlug, pageId);
    runInAction(() => {
      // the API moves the subpages up one level
      const removed = this.data[pageId];
      for (const page of Object.values(this.data)) {
        if (page.parent === pageId) page.parent = removed?.parent ?? null;
      }
      unset(this.data, [pageId]);
      this.archivedPageIds = this.archivedPageIds.filter((id) => id !== pageId);
    });
  };
}
