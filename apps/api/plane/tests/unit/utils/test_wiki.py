# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Pure rules of the workspace wiki page tree (G4)."""

import pytest

from plane.utils.wiki import (
    MAX_WIKI_DEPTH,
    MOVE_CYCLE,
    MOVE_SELF,
    MOVE_TOO_DEEP,
    ancestors,
    can_manage,
    can_see,
    depth_of,
    find_move_problem,
    subtree_height,
)

# a -> b -> c, d next to a, e under d
TREE = {"a": None, "b": "a", "c": "b", "d": None, "e": "d"}


@pytest.mark.unit
class TestTreeShape:
    def test_ancestors_nearest_first(self):
        assert ancestors(TREE, "c") == ["b", "a"]
        assert ancestors(TREE, "a") == []
        assert ancestors(TREE, "missing") == []

    def test_depth_counts_the_page_itself(self):
        assert [depth_of(TREE, key) for key in "abcde"] == [1, 2, 3, 1, 2]

    def test_subtree_height(self):
        assert subtree_height(TREE, "a") == 3
        assert subtree_height(TREE, "b") == 2
        assert subtree_height(TREE, "c") == 1
        assert subtree_height(TREE, "missing") == 1

    def test_stale_loop_in_the_data_does_not_hang(self):
        loop = {"x": "y", "y": "x"}

        assert ancestors(loop, "x") == ["y"]
        assert subtree_height(loop, "x") == 2


@pytest.mark.unit
class TestFindMoveProblem:
    def test_a_page_can_move_to_another_branch_or_to_the_root(self):
        assert find_move_problem(TREE, "c", "d") is None
        assert find_move_problem(TREE, "b", None) is None
        assert find_move_problem(TREE, "e", "a") is None

    def test_not_under_itself(self):
        assert find_move_problem(TREE, "a", "a") == MOVE_SELF

    @pytest.mark.parametrize("page_id,parent", [("a", "b"), ("a", "c"), ("b", "c")])
    def test_not_under_a_descendant(self, page_id, parent):
        assert find_move_problem(TREE, page_id, parent) == MOVE_CYCLE

    def test_keeps_within_the_depth_limit(self):
        chain = {str(n): (str(n - 1) if n > 1 else None) for n in range(1, MAX_WIKI_DEPTH + 1)}
        chain["loose"] = None

        assert find_move_problem(chain, "loose", str(MAX_WIKI_DEPTH - 1)) is None
        assert find_move_problem(chain, "loose", str(MAX_WIKI_DEPTH)) == MOVE_TOO_DEEP

    def test_the_subtree_counts_towards_the_depth(self):
        tree = {"p": None, "q": "p", "r": "q", "s": None, "t": "s"}

        assert find_move_problem(tree, "p", "t", max_depth=5) is None
        assert find_move_problem(tree, "p", "t", max_depth=4) == MOVE_TOO_DEEP

    def test_a_new_page_has_no_subtree(self):
        tree = {**TREE, "new": "c"}

        assert find_move_problem(tree, "new", "c", max_depth=4) is None
        assert find_move_problem(tree, "new", "c", max_depth=3) == MOVE_TOO_DEEP


@pytest.mark.unit
class TestWhoSeesAndManages:
    def test_public_page_is_seen_by_everyone_private_only_by_its_owner(self):
        assert can_see(0, "owner", "other")
        assert can_see(1, "owner", "owner")
        assert not can_see(1, "owner", "other")

    def test_owner_or_workspace_admin_manages(self):
        assert can_manage("owner", "owner", False)
        assert can_manage("owner", "other", True)
        assert not can_manage("owner", "other", False)
