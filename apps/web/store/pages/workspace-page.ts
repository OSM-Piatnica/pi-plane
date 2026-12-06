/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { action, computed, makeObservable, observable } from "mobx";
import { EPageAccess } from "@plane/constants";
import { EUserWorkspaceRoles } from "@plane/types";
import type { TPage } from "@plane/types";
import { WorkspacePageService } from "@/services/page";
import type { RootStore } from "@/store/root.store";
import { BasePage } from "./base-page";
import type { TPageInstance } from "./base-page";

const workspacePageService = new WorkspacePageService();

export type TWorkspacePage = TPageInstance & {
  /** the page this one is nested under, null for a root page */
  parent: string | null;
  sort_order: number | undefined;
  /** moves the page under another page (null: to the root) */
  moveTo: (parentId: string | null) => Promise<void>;
};

/**
 * A page of the workspace wiki: a page without a project (`docs/wiki.md`). The same instance as a project page for
 * the editor and its menus; what differs is where it is saved and who may do what. The permissions mirror the
 * API (`plane/utils/wiki.py`), which is the authority: guests never reach a workspace page, a private page is the
 * owner's, and archive, lock and delete are for the owner or a workspace admin.
 */
export class WorkspacePage extends BasePage implements TWorkspacePage {
  parent: string | null;
  sort_order: number | undefined;

  constructor(store: RootStore, page: TPage & { parent?: string | null; sort_order?: number }) {
    const workspaceSlug = () => store.router.workspaceSlug?.toString();
    const call = <T>(run: (slug: string, pageId: string) => Promise<T>): Promise<T> => {
      const slug = workspaceSlug();
      if (!slug || !page.id) throw new Error("Missing required fields.");
      return run(slug, page.id);
    };
    super(store, page, {
      update: (payload) => call((slug, id) => workspacePageService.update(slug, id, payload)),
      updateDescription: (document) => call((slug, id) => workspacePageService.updateDescription(slug, id, document)),
      updateAccess: (payload) => call((slug, id) => workspacePageService.updateAccess(slug, id, payload)),
      lock: () => call((slug, id) => workspacePageService.lock(slug, id)),
      unlock: () => call((slug, id) => workspacePageService.unlock(slug, id)),
      archive: () => call((slug, id) => workspacePageService.archive(slug, id)),
      restore: () => call((slug, id) => workspacePageService.restore(slug, id)),
      duplicate: () => Promise.reject(new Error("Workspace pages cannot be duplicated.")),
    });
    this.parent = page.parent ?? null;
    this.sort_order = page.sort_order;
    makeObservable(this, {
      parent: observable.ref,
      sort_order: observable.ref,
      moveTo: action,
      isWorkspaceAdmin: computed,
      canCurrentUserAccessPage: computed,
      canCurrentUserEditPage: computed,
      canCurrentUserDuplicatePage: computed,
      canCurrentUserLockPage: computed,
      canCurrentUserChangeAccess: computed,
      canCurrentUserArchivePage: computed,
      canCurrentUserDeletePage: computed,
      canCurrentUserFavoritePage: computed,
      canCurrentUserMovePage: computed,
      isContentEditable: computed,
    });
  }

  get isWorkspaceAdmin() {
    const { workspaceSlug } = this.rootStore.router;
    if (!workspaceSlug) return false;
    return (
      this.rootStore.user.permission.getWorkspaceRoleByWorkspaceSlug(workspaceSlug.toString()) ===
      EUserWorkspaceRoles.ADMIN
    );
  }

  private get isPublic() {
    return this.access === EPageAccess.PUBLIC;
  }

  get canCurrentUserAccessPage() {
    return this.isPublic || this.isCurrentUserOwner;
  }

  get canCurrentUserEditPage() {
    return this.isPublic || this.isCurrentUserOwner;
  }

  /** workspace pages are not duplicated: a copy would need its own place in the tree and its assets copied */
  get canCurrentUserDuplicatePage() {
    return false;
  }

  get canCurrentUserLockPage() {
    return this.isCurrentUserOwner || this.isWorkspaceAdmin;
  }

  get canCurrentUserChangeAccess() {
    return this.isCurrentUserOwner;
  }

  get canCurrentUserArchivePage() {
    return this.isCurrentUserOwner || this.isWorkspaceAdmin;
  }

  get canCurrentUserDeletePage() {
    return this.isCurrentUserOwner || this.isWorkspaceAdmin;
  }

  /** favorites are built on the project page machinery, which needs a project */
  get canCurrentUserFavoritePage() {
    return false;
  }

  /** moving is offered by the wiki's own "Move" dialog (nesting), not by the project move control */
  get canCurrentUserMovePage() {
    return this.canCurrentUserEditPage && !this.archived_at;
  }

  get isContentEditable() {
    return !this.archived_at && !this.is_locked && this.canCurrentUserEditPage;
  }

  /** Puts the page under another page; the API refuses a loop, an archived parent and too deep a nesting */
  moveTo = async (parentId: string | null) => {
    const previous = { parent: this.parent, sort_order: this.sort_order };
    const slug = this.rootStore.router.workspaceSlug?.toString();
    if (!slug || !this.id) throw new Error("Missing required fields.");
    try {
      const updated = await workspacePageService.update(slug, this.id, { parent: parentId });
      this.mutateProperties(updated, false);
      this.parent = (updated as { parent?: string | null }).parent ?? null;
      this.sort_order = (updated as { sort_order?: number }).sort_order;
    } catch (error) {
      this.parent = previous.parent;
      this.sort_order = previous.sort_order;
      throw error;
    }
  };

  getRedirectionLink = () => `/${this.rootStore.router.workspaceSlug}/wiki/${this.id}`;
}
