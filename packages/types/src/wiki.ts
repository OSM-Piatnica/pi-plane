/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { TLogoProps } from "./common";

/**
 * The workspace wiki (roadmap G4, `docs/wiki.md`): pages that belong to the workspace, not to a project.
 * They are returned by `/api/workspaces/:slug/wiki/pages/` in the shape of `TPage`; these types are what the wiki
 * adds to it.
 */

/** The part of a page the tree needs */
export type TWikiTreePage = {
  id: string;
  name: string | undefined;
  parent: string | null | undefined;
  sort_order?: number | undefined;
};

/** A node of the page tree */
export type TWikiTreeNode<TPageLike extends TWikiTreePage = TWikiTreePage> = {
  page: TPageLike;
  depth: number;
  children: TWikiTreeNode<TPageLike>[];
};

/** A row of the flattened tree, as the sidebar draws it */
export type TWikiTreeRow<TPageLike extends TWikiTreePage = TWikiTreePage> = {
  page: TPageLike;
  depth: number;
  hasChildren: boolean;
  isExpanded: boolean;
};

/** One project of the "Projects" section of the wiki sidebar, with the pages the person may open */
export type TWikiProjectPages = {
  project: {
    id: string;
    name: string;
    identifier: string;
    logo_props: TLogoProps | null | undefined;
  };
  pages: {
    id: string;
    name: string;
    parent: string | null;
    access: number;
    logo_props: TLogoProps | null | undefined;
  }[];
  /** the project has more pages than the section lists */
  has_more: boolean;
};
