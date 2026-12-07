/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { describe, expect, it } from "vitest";
import type { TWikiTreePage } from "@plane/types";
import {
  buildWikiTree,
  canAddWikiSubpage,
  flattenWikiTree,
  getWikiAncestorIds,
  getWikiDescendantIds,
  getWikiMoveTargets,
} from "../src/wiki";

const page = (id: string, parent: string | null = null, sort_order = 0, name = id): TWikiTreePage => ({
  id,
  name,
  parent,
  sort_order,
});

// a (b (c)), d (e)
const PAGES = [page("a", null, 1), page("b", "a", 1), page("c", "b", 1), page("d", null, 2), page("e", "d", 1)];

describe("buildWikiTree", () => {
  it("nests pages under their parent, in sort order", () => {
    const tree = buildWikiTree([page("b", "a", 2), page("x", "a", 1), page("a", null, 1)]);

    expect(tree.map((node) => node.page.id)).toEqual(["a"]);
    expect(tree[0].children.map((node) => node.page.id)).toEqual(["x", "b"]);
    expect(tree[0].children[0].depth).toBe(2);
  });

  it("breaks ties by name", () => {
    const tree = buildWikiTree([page("1", null, 1, "Zeta"), page("2", null, 1, "Alpha")]);

    expect(tree.map((node) => node.page.name)).toEqual(["Alpha", "Zeta"]);
  });

  it("shows a page whose parent is not in the list at the root", () => {
    const tree = buildWikiTree([page("child", "private-parent"), page("other")]);

    expect(tree.map((node) => node.page.id).toSorted()).toEqual(["child", "other"]);
  });

  it("does not lose or repeat pages of a stale loop", () => {
    const tree = buildWikiTree([page("x", "y", 1), page("y", "x", 2), page("self", "self")]);
    const ids: string[] = [];
    const visit = (nodes: typeof tree) =>
      nodes.forEach((node) => {
        ids.push(node.page.id);
        visit(node.children);
      });
    visit(tree);

    expect(ids.toSorted()).toEqual(["self", "x", "y"]);
  });

  it("is empty for no pages", () => {
    expect(buildWikiTree([])).toEqual([]);
  });
});

describe("flattenWikiTree", () => {
  it("lists only the open branches", () => {
    const tree = buildWikiTree(PAGES);

    expect(flattenWikiTree(tree, new Set()).map((row) => row.page.id)).toEqual(["a", "d"]);
    expect(flattenWikiTree(tree, new Set(["a"])).map((row) => row.page.id)).toEqual(["a", "b", "d"]);
    expect(flattenWikiTree(tree, new Set(["a", "b", "d"])).map((row) => [row.page.id, row.depth])).toEqual([
      ["a", 1],
      ["b", 2],
      ["c", 3],
      ["d", 1],
      ["e", 2],
    ]);
  });

  it("says whether a row has children and is open", () => {
    const rows = flattenWikiTree(buildWikiTree(PAGES), new Set(["a"]));

    expect(rows.find((row) => row.page.id === "a")).toMatchObject({ hasChildren: true, isExpanded: true });
    expect(rows.find((row) => row.page.id === "b")).toMatchObject({ hasChildren: true, isExpanded: false });
    expect(rows.find((row) => row.page.id === "d")).toMatchObject({ hasChildren: true, isExpanded: false });
  });
});

describe("ancestors and descendants", () => {
  it("lists the ancestors nearest first", () => {
    expect(getWikiAncestorIds(PAGES, "c")).toEqual(["b", "a"]);
    expect(getWikiAncestorIds(PAGES, "a")).toEqual([]);
    expect(getWikiAncestorIds(PAGES, "missing")).toEqual([]);
  });

  it("stops at a loop", () => {
    expect(getWikiAncestorIds([page("x", "y"), page("y", "x")], "x")).toEqual(["y"]);
  });

  it("lists everything below a page", () => {
    expect(getWikiDescendantIds(PAGES, "a").toSorted()).toEqual(["b", "c"]);
    expect(getWikiDescendantIds(PAGES, "c")).toEqual([]);
  });
});

describe("getWikiMoveTargets", () => {
  it("leaves out the page and its subpages", () => {
    const ids = getWikiMoveTargets(PAGES, "a").map((row) => row.page.id);

    expect(ids).toEqual(["d", "e"]);
  });

  it("offers the other branches, with their depth", () => {
    const rows = getWikiMoveTargets(PAGES, "c");

    expect(rows.map((row) => [row.page.id, row.depth])).toEqual([
      ["a", 1],
      ["b", 2],
      ["d", 1],
      ["e", 2],
    ]);
  });

  it("keeps the moved subtree within the depth limit", () => {
    // a (b (c)) is 3 levels high: under e (depth 2) it would reach depth 5
    expect(getWikiMoveTargets(PAGES, "a", 5).map((row) => row.page.id)).toEqual(["d", "e"]);
    expect(getWikiMoveTargets(PAGES, "a", 4).map((row) => row.page.id)).toEqual(["d"]);
    expect(getWikiMoveTargets(PAGES, "a", 3).map((row) => row.page.id)).toEqual([]);
  });
});

describe("canAddWikiSubpage", () => {
  it("is false at the deepest level", () => {
    expect(canAddWikiSubpage(PAGES, "c", 3)).toBe(false);
    expect(canAddWikiSubpage(PAGES, "c", 4)).toBe(true);
    expect(canAddWikiSubpage(PAGES, "a", 2)).toBe(true);
  });
});
