/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { action, computed, makeObservable, observable, runInAction } from "mobx";
import type {
  TApprovalListFilters,
  TApprovalListItem,
  TApprovalListResponse,
  TApprovalListSection,
  TApprovalListView,
  TApprovalStatus,
} from "@plane/types";
import { EMPTY_APPROVAL_FILTERS, buildApprovalCard, buildApprovalListQuery } from "@plane/utils";
import type { TApprovalCard } from "@plane/utils";
import { ApprovalService } from "@/services/approval.service";

type TListApi = Pick<ApprovalService, "listWorkspace">;

/** Acceptances per page of the cards and the list; the board takes the largest page the API allows */
export const APPROVAL_LIST_PAGE_SIZE = 48;
export const APPROVAL_BOARD_PAGE_SIZE = 200;
/** The most acceptances one CSV file holds */
export const APPROVAL_CSV_LIMIT = 2000;

const EMPTY_STAGE_COUNTS: Record<TApprovalStatus, number> = {
  preparation: 0,
  in_approval: 0,
  corrections_requested: 0,
  approved: 0,
};

export interface IApprovalListStore {
  section: TApprovalListSection;
  view: TApprovalListView;
  filters: TApprovalListFilters;
  items: TApprovalListItem[];
  /** How many acceptances match the section and the filters, of which `items` holds the first ones */
  total: number;
  today: string;
  sectionCounts: Record<TApprovalListSection, number>;
  stageCounts: Record<TApprovalStatus, number>;
  isLoading: boolean;
  isLoadingMore: boolean;
  error: unknown;
  /** The cards of `items`, ready to show */
  cards: TApprovalCard[];
  hasMore: boolean;
  setSection: (section: TApprovalListSection) => void;
  setView: (view: TApprovalListView) => void;
  setFilters: (filters: Partial<TApprovalListFilters>) => void;
  clearFilters: () => void;
  fetchList: (workspaceSlug: string) => Promise<void>;
  /** The numbers next to the sections alone, for a page that does not load the list */
  fetchSectionCounts: (workspaceSlug: string) => Promise<void>;
  loadMore: (workspaceSlug: string) => Promise<void>;
  /** Every acceptance that matches, page by page, up to `APPROVAL_CSV_LIMIT`; nothing is kept */
  fetchAllForExport: (workspaceSlug: string) => Promise<TApprovalListItem[]>;
}

/** The list of acceptances of the Approvals app (C6, `docs/approvals-app.md`) */
export class ApprovalListStore implements IApprovalListStore {
  section: TApprovalListSection = "all";
  view: TApprovalListView = "cards";
  filters: TApprovalListFilters = { ...EMPTY_APPROVAL_FILTERS };
  items: TApprovalListItem[] = [];
  total = 0;
  today = "";
  sectionCounts: Record<TApprovalListSection, number> = { all: 0, waiting: 0, owned: 0 };
  stageCounts: Record<TApprovalStatus, number> = { ...EMPTY_STAGE_COUNTS };
  isLoading = false;
  isLoadingMore = false;
  error: unknown = undefined;
  private api: TListApi;
  /** Counts the loads, so the answer of an older one is dropped */
  private generation = 0;

  constructor(api: TListApi = new ApprovalService()) {
    makeObservable<ApprovalListStore, "api" | "generation">(this, {
      section: observable,
      view: observable,
      filters: observable.ref,
      items: observable.ref,
      total: observable,
      today: observable,
      sectionCounts: observable.ref,
      stageCounts: observable.ref,
      isLoading: observable,
      isLoadingMore: observable,
      error: observable.ref,
      api: false,
      generation: false,
      cards: computed,
      hasMore: computed,
      setSection: action,
      setView: action,
      setFilters: action,
      clearFilters: action,
      fetchList: action,
      fetchSectionCounts: action,
      loadMore: action,
    });
    this.api = api;
  }

  get cards(): TApprovalCard[] {
    return this.items.map((item) => buildApprovalCard(item, this.today));
  }

  get hasMore(): boolean {
    return this.items.length < this.total;
  }

  setSection = (section: TApprovalListSection) => {
    this.section = section;
  };

  setView = (view: TApprovalListView) => {
    this.view = view;
  };

  setFilters = (filters: Partial<TApprovalListFilters>) => {
    this.filters = { ...this.filters, ...filters };
  };

  clearFilters = () => {
    this.filters = { ...EMPTY_APPROVAL_FILTERS, orderBy: this.filters.orderBy };
  };

  private pageSize(): number {
    return this.view === "board" ? APPROVAL_BOARD_PAGE_SIZE : APPROVAL_LIST_PAGE_SIZE;
  }

  private fetchPage(workspaceSlug: string, offset: number, limit: number): Promise<TApprovalListResponse> {
    return this.api.listWorkspace(workspaceSlug, buildApprovalListQuery(this.section, this.filters, { limit, offset }));
  }

  fetchList = async (workspaceSlug: string): Promise<void> => {
    const generation = ++this.generation;
    this.isLoading = true;
    this.error = undefined;
    try {
      // oxlint-disable-next-line no-await-in-loop -- pages depend on the running count
      const response = await this.fetchPage(workspaceSlug, 0, this.pageSize());
      runInAction(() => {
        if (generation !== this.generation) return;
        this.items = response.results;
        this.total = response.count;
        this.today = response.today;
        this.sectionCounts = response.section_counts;
        this.stageCounts = response.stage_counts;
      });
    } catch (error) {
      runInAction(() => {
        if (generation === this.generation) this.error = error;
      });
    } finally {
      runInAction(() => {
        if (generation === this.generation) this.isLoading = false;
      });
    }
  };

  fetchSectionCounts = async (workspaceSlug: string): Promise<void> => {
    // the counts ignore the filters, and the smallest page is enough; a failure keeps the numbers there are
    const query = buildApprovalListQuery("all", EMPTY_APPROVAL_FILTERS, { limit: 1, offset: 0 });
    const response = await this.api.listWorkspace(workspaceSlug, query);
    runInAction(() => {
      this.sectionCounts = response.section_counts;
    });
  };

  loadMore = async (workspaceSlug: string): Promise<void> => {
    if (this.isLoadingMore || this.isLoading || !this.hasMore) return;
    const generation = this.generation;
    this.isLoadingMore = true;
    try {
      // oxlint-disable-next-line no-await-in-loop -- pages depend on the running count
      const response = await this.fetchPage(workspaceSlug, this.items.length, this.pageSize());
      runInAction(() => {
        if (generation !== this.generation) return;
        this.items = [...this.items, ...response.results];
        this.total = response.count;
      });
    } catch (error) {
      runInAction(() => {
        if (generation === this.generation) this.error = error;
      });
    } finally {
      runInAction(() => {
        this.isLoadingMore = false;
      });
    }
  };

  fetchAllForExport = async (workspaceSlug: string): Promise<TApprovalListItem[]> => {
    const all: TApprovalListItem[] = [];
    while (all.length < APPROVAL_CSV_LIMIT) {
      // oxlint-disable-next-line no-await-in-loop -- pages depend on the running count
      const response = await this.fetchPage(workspaceSlug, all.length, APPROVAL_BOARD_PAGE_SIZE);
      all.push(...response.results);
      if (response.results.length === 0 || all.length >= response.count) break;
    }
    return all.slice(0, APPROVAL_CSV_LIMIT);
  };
}
