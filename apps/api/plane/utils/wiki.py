# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Workspace wiki: which pages are workspace pages, who sees them, and the rules of the page tree.

A workspace page is a ``Page`` with ``is_global`` set and no active ``ProjectPage`` link, so none of the project
page endpoints (they all join through ``projects``) can reach it. The wiki endpoints in
``plane.app.views.page.wiki`` are the only way in. See ``docs/wiki.md``.

The tree rules are pure functions over a ``{page_id: parent_id}`` mapping so they can be tested without a database.
"""

# The deepest nesting of workspace pages: a root page is at depth 1.
MAX_WIKI_DEPTH = 8

MOVE_SELF = "self"
MOVE_CYCLE = "cycle"
MOVE_TOO_DEEP = "too_deep"


def ancestors(parent_of, page_id):
    """The ids above ``page_id``, nearest first. Stops at a repeated id, so a cycle in stale data cannot loop."""
    seen = {page_id}
    result = []
    current = parent_of.get(page_id)
    while current is not None and current not in seen:
        result.append(current)
        seen.add(current)
        current = parent_of.get(current)
    return result


def depth_of(parent_of, page_id):
    """1 for a root page, 2 for its child, and so on."""
    return len(ancestors(parent_of, page_id)) + 1


def subtree_height(parent_of, page_id):
    """The levels of the page and everything below it: 1 for a page without children."""
    children = {}
    for child, parent in parent_of.items():
        if parent is not None:
            children.setdefault(parent, []).append(child)
    height = 1
    frontier = [page_id]
    seen = {page_id}
    while frontier:
        next_frontier = []
        for current in frontier:
            for child in children.get(current, []):
                if child not in seen:
                    seen.add(child)
                    next_frontier.append(child)
        if next_frontier:
            height += 1
        frontier = next_frontier
    return height


def find_move_problem(parent_of, page_id, new_parent_id, max_depth=MAX_WIKI_DEPTH):
    """Why ``page_id`` cannot go under ``new_parent_id`` (None: to the root), or None when it can.

    ``parent_of`` maps every workspace page, archived ones included, to its parent id. A page cannot go under itself
    or under one of its own descendants (that would cut the subtree off from the root as a loop), and the page with
    its subtree must still fit in ``max_depth`` levels.
    """
    if new_parent_id is None:
        return MOVE_TOO_DEEP if subtree_height(parent_of, page_id) > max_depth else None
    if new_parent_id == page_id:
        return MOVE_SELF
    if page_id in ancestors(parent_of, new_parent_id):
        return MOVE_CYCLE
    if depth_of(parent_of, new_parent_id) + subtree_height(parent_of, page_id) > max_depth:
        return MOVE_TOO_DEEP
    return None


def can_see(page_access, page_owner_id, user_id):
    """A public page is seen by every wiki user, a private page only by its owner."""
    return page_owner_id == user_id or page_access == 0


def can_manage(page_owner_id, user_id, is_workspace_admin):
    """Archive, restore, delete and lock: the owner or a workspace admin (who must be able to see the page)."""
    return page_owner_id == user_id or is_workspace_admin


def workspace_pages(workspace_id):
    """The workspace pages of a workspace: global pages that no project holds."""
    from django.db.models import Exists, OuterRef

    from plane.db.models import Page, ProjectPage

    held = ProjectPage.objects.filter(page_id=OuterRef("pk"), deleted_at__isnull=True)
    return Page.objects.filter(workspace_id=workspace_id, is_global=True).filter(~Exists(held))


def visible_workspace_pages(workspace_id, user):
    """The workspace pages ``user`` may open: public ones and their own private ones."""
    from django.db.models import Q

    return workspace_pages(workspace_id).filter(Q(owned_by=user) | Q(access=0))


def can_use_wiki_page(user, workspace_id, page_id):
    """Whether ``user`` is a workspace admin or member who may open the workspace page ``page_id``.

    Used where something is bound to a page without going through the wiki endpoints, such as an image uploaded into
    the page. A guest, a person outside the workspace and a private page of someone else all answer False.
    """
    from plane.db.models import WorkspaceMember

    is_editor = WorkspaceMember.objects.filter(
        workspace_id=workspace_id, member=user, is_active=True, deleted_at__isnull=True, role__in=[15, 20]
    ).exists()
    return is_editor and visible_workspace_pages(workspace_id, user).filter(pk=page_id).exists()
