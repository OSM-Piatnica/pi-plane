/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { MAX_WIKI_DEPTH } from "@plane/constants";
import type { TWikiTreeNode, TWikiTreePage, TWikiTreeRow } from "@plane/types";

/**
 * The page tree of the workspace wiki (roadmap G4, `docs/wiki.md`). Pure functions over the flat list the API
 * returns; the API holds the same rules (`apps/api/plane/utils/wiki.py`).
 */

const byOrder = (a: TWikiTreePage, b: TWikiTreePage): number => {
  const aOrder = a.sort_order ?? Number.POSITIVE_INFINITY;
  const bOrder = b.sort_order ?? Number.POSITIVE_INFINITY;
  if (aOrder !== bOrder) return aOrder < bOrder ? -1 : 1;
  return (a.name ?? "").localeCompare(b.name ?? "");
};

/**
 * Builds the tree. A page whose parent is not in the list (the parent is private to someone else, archived or
 * not loaded) is shown at the root instead of being lost. A loop in stale data cannot hang it: a page is placed
 * once, under the first parent that reaches it.
 */
export const buildWikiTree = <TPageLike extends TWikiTreePage>(
  pages: readonly TPageLike[]
): TWikiTreeNode<TPageLike>[] => {
  const ids = new Set(pages.map((page) => page.id));
  const childrenOf = new Map<string | null, TPageLike[]>();
  for (const page of pages) {
    const parent = page.parent && ids.has(page.parent) && page.parent !== page.id ? page.parent : null;
    childrenOf.set(parent, [...(childrenOf.get(parent) ?? []), page]);
  }
  const placed = new Set<string>();
  const build = (parent: string | null, depth: number): TWikiTreeNode<TPageLike>[] =>
    (childrenOf.get(parent) ?? [])
      .toSorted(byOrder)
      .filter((page) => !placed.has(page.id))
      .map((page) => {
        placed.add(page.id);
        return { page, depth, children: build(page.id, depth + 1) };
      });
  const roots = build(null, 1);
  // pages of a loop (each the parent of the next) are not reachable from the root: show them at the root
  const unreached = pages.filter((page) => !placed.has(page.id)).toSorted(byOrder);
  for (const page of unreached) {
    if (placed.has(page.id)) continue;
    placed.add(page.id);
    roots.push({ page, depth: 1, children: build(page.id, 2) });
  }
  return roots;
};

/** The tree as rows for a sidebar: a branch shows its children only while its id is in `expandedIds` */
export const flattenWikiTree = <TPageLike extends TWikiTreePage>(
  nodes: readonly TWikiTreeNode<TPageLike>[],
  expandedIds: ReadonlySet<string>
): TWikiTreeRow<TPageLike>[] => {
  const rows: TWikiTreeRow<TPageLike>[] = [];
  const visit = (node: TWikiTreeNode<TPageLike>) => {
    const isExpanded = expandedIds.has(node.page.id);
    rows.push({ page: node.page, depth: node.depth, hasChildren: node.children.length > 0, isExpanded });
    if (isExpanded) node.children.forEach(visit);
  };
  nodes.forEach(visit);
  return rows;
};

/** The ids above a page, nearest first (for the breadcrumb and for unfolding the path to the open page) */
export const getWikiAncestorIds = (pages: readonly TWikiTreePage[], pageId: string): string[] => {
  const parentOf = new Map(pages.map((page) => [page.id, page.parent ?? null] as const));
  const result: string[] = [];
  const seen = new Set<string>([pageId]);
  let current = parentOf.get(pageId) ?? null;
  while (current && !seen.has(current)) {
    result.push(current);
    seen.add(current);
    current = parentOf.get(current) ?? null;
  }
  return result;
};

/** The ids of everything below a page */
export const getWikiDescendantIds = (pages: readonly TWikiTreePage[], pageId: string): string[] => {
  const childrenOf = new Map<string, string[]>();
  for (const page of pages) {
    if (page.parent) childrenOf.set(page.parent, [...(childrenOf.get(page.parent) ?? []), page.id]);
  }
  const result: string[] = [];
  const seen = new Set<string>([pageId]);
  const queue = [pageId];
  while (queue.length > 0) {
    const current = queue.shift() as string;
    for (const child of childrenOf.get(current) ?? []) {
      if (seen.has(child)) continue;
      seen.add(child);
      result.push(child);
      queue.push(child);
    }
  }
  return result;
};

/**
 * The pages a page may be moved under, as rows of the tree with every branch open: not itself, not anything below
 * it (a loop), and only where the page with its own subpages still fits in `maxDepth` levels.
 */
export const getWikiMoveTargets = <TPageLike extends TWikiTreePage>(
  pages: readonly TPageLike[],
  pageId: string,
  maxDepth: number = MAX_WIKI_DEPTH
): TWikiTreeRow<TPageLike>[] => {
  const excluded = new Set([pageId, ...getWikiDescendantIds(pages, pageId)]);
  const tree = buildWikiTree(pages);
  const subtreeHeight = 1 + Math.max(0, ...getWikiDescendantDepths(pages, pageId));
  const rows = flattenWikiTree(tree, new Set(pages.map((page) => page.id)));
  return rows.filter((row) => !excluded.has(row.page.id) && row.depth + subtreeHeight <= maxDepth);
};

/** How many levels below the page each of its descendants is (1 for a child) */
const getWikiDescendantDepths = (pages: readonly TWikiTreePage[], pageId: string): number[] => {
  const childrenOf = new Map<string, string[]>();
  for (const page of pages) {
    if (page.parent) childrenOf.set(page.parent, [...(childrenOf.get(page.parent) ?? []), page.id]);
  }
  const depths: number[] = [];
  const seen = new Set<string>([pageId]);
  let frontier = [pageId];
  let level = 0;
  while (frontier.length > 0) {
    level += 1;
    const next: string[] = [];
    for (const id of frontier) {
      for (const child of childrenOf.get(id) ?? []) {
        if (seen.has(child)) continue;
        seen.add(child);
        next.push(child);
        depths.push(level);
      }
    }
    frontier = next;
  }
  return depths;
};

/** Whether a page may be given a new subpage: the new page would be at depth `depth(page) + 1` */
export const canAddWikiSubpage = (
  pages: readonly TWikiTreePage[],
  pageId: string,
  maxDepth: number = MAX_WIKI_DEPTH
): boolean => getWikiAncestorIds(pages, pageId).length + 2 <= maxDepth;
