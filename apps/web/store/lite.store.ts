/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { action, computed, makeObservable, observable, runInAction } from "mobx";
import type { TFocus } from "@plane/types";
import { buildLiteHomeSections } from "@/helpers/lite";
import type { TLiteHomeSection } from "@/helpers/lite";
import { FocusService } from "@/services/focus.service";

type TFocusApi = Pick<FocusService, "getWorkspaceFocus">;

/** Work items per focus list on the Lite home; the API allows up to 200 */
export const LITE_FOCUS_LIMIT = 100;

export interface ILiteStore {
  /** The focus lists of `workspaceSlug`, once loaded */
  focus: TFocus | undefined;
  /** The workspace the data belongs to; another workspace starts empty */
  workspaceSlug: string | undefined;
  /** The sections of the Lite home, empty until the focus lists are loaded */
  homeSections: TLiteHomeSection[];
  fetchFocus: (workspaceSlug: string) => Promise<TFocus>;
}

/** Data of the "My tasks" (Lite) app (`docs/lite.md`) */
export class LiteStore implements ILiteStore {
  focus: TFocus | undefined = undefined;
  workspaceSlug: string | undefined = undefined;
  private focusService: TFocusApi;

  constructor(focusService: TFocusApi = new FocusService()) {
    makeObservable<LiteStore, "focusService">(this, {
      focus: observable.ref,
      workspaceSlug: observable,
      focusService: false,
      homeSections: computed,
      fetchFocus: action,
    });
    this.focusService = focusService;
  }

  get homeSections(): TLiteHomeSection[] {
    return this.focus ? buildLiteHomeSections(this.focus) : [];
  }

  private selectWorkspace(workspaceSlug: string) {
    if (this.workspaceSlug === workspaceSlug) return;
    this.workspaceSlug = workspaceSlug;
    this.focus = undefined;
  }

  fetchFocus = async (workspaceSlug: string): Promise<TFocus> => {
    this.selectWorkspace(workspaceSlug);
    const focus = await this.focusService.getWorkspaceFocus(workspaceSlug, LITE_FOCUS_LIMIT);
    runInAction(() => {
      // an answer for a workspace the user has left in the meantime is dropped
      if (this.workspaceSlug === workspaceSlug) this.focus = focus;
    });
    return focus;
  };
}
