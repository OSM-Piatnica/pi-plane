/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { action, autorun, computed, makeObservable, observable } from "mobx";
import { buildRoadmapRows } from "@/helpers/initiative-roadmap";
import type { TRoadmapRow } from "@/helpers/initiative-roadmap";
import type { RootStore } from "@/store/root.store";
import { BaseTimeLineStore } from "@/store/timeline/base-timeline.store";
import type { IBaseTimelineStore } from "@/store/timeline/base-timeline.store";

export interface IInitiativesTimeLineStore extends IBaseTimelineStore {
  /** The rows of the roadmap in display order (`helpers/initiative-roadmap.ts`) */
  rows: TRoadmapRow[];
  rowIds: string[];
  getRowById: (rowId: string) => TRoadmapRow | undefined;
  isCollapsed: (initiativeId: string) => boolean;
  toggleCollapsed: (initiativeId: string) => void;
}

/**
 * The timeline of the initiatives roadmap: goals, initiatives and their projects, built from the initiative store and
 * the project store. The bars of goals and initiatives roll up from what is below them where they have no own date.
 */
export class InitiativesTimeLineStore extends BaseTimeLineStore implements IInitiativesTimeLineStore {
  collapsedIds: Set<string> = new Set();

  constructor(_rootStore: RootStore) {
    super(_rootStore);
    makeObservable(this, {
      collapsedIds: observable,
      rows: computed,
      rowMap: computed,
      rowIds: computed,
      toggleCollapsed: action,
    });

    // react-doctor-disable-next-line mobx-reaction-disposer-discarded -- store lives for the whole app session and has no teardown hook
    autorun(() => {
      // nothing to build before the chart sets its rows, by then the root store has all its stores
      if (!this.blockIds) return;
      const rowMap = this.rowMap;
      this.updateBlocks(
        (rowId) => rowMap[rowId],
        undefined,
        undefined,
        (rowId) => rowMap[rowId]?.rollup
      );
    });
  }

  get rows(): TRoadmapRow[] {
    // the root store builds this store before the initiative store; nothing is shown until both exist
    const initiative = this.rootStore?.initiative;
    const projects = this.rootStore?.projectRoot?.project;
    if (!initiative || !projects) return [];
    return buildRoadmapRows(initiative.tree, (projectId) => projects.getProjectById(projectId), this.collapsedIds);
  }

  get rowMap(): Record<string, TRoadmapRow> {
    return Object.fromEntries(this.rows.map((row) => [row.id, row]));
  }

  get rowIds(): string[] {
    return this.rows.map((row) => row.id);
  }

  getRowById = (rowId: string) => this.rowMap[rowId];

  isCollapsed = (initiativeId: string) => this.collapsedIds.has(initiativeId);

  toggleCollapsed = (initiativeId: string) => {
    if (this.collapsedIds.has(initiativeId)) this.collapsedIds.delete(initiativeId);
    else this.collapsedIds.add(initiativeId);
  };
}
