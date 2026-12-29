# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# Modified by Okręgowa Spółdzielnia Mleczarska w Piątnicy in 2026.
# See the LICENSE file for details.

# Third party imports
from rest_framework import status
from rest_framework.response import Response

# Module imports
from plane.app.permissions import ROLE
from plane.app.views.base import BaseAPIView
from plane.db.models import Page, Project, ProjectPage, Workspace
from plane.utils.wiki import can_use_wiki_page
from plane.utils.workspace_features import is_workspace_feature_enabled


class PageLiveAccessEndpoint(BaseAPIView):
    """Tell the live server whether the session user may open a page's collaboration socket.

    Hocuspocus loads a document once and hands it to every later connection without fetching
    it again, so the live server asks here on every connection with the user's own cookie.
    The rules mirror ProjectPagePermission: an active project member, only the owner for a
    private page, and guests only reach their own pages unless the project enables
    guest_view_all_features. A denial is always a 404 so it never confirms the page exists.

    `?action=view` answers {project_id, read_only, frozen}; `?action=edit` answers {project_id} only
    for a user whose role may change the page. frozen means the page is locked or archived, so nobody
    may change it for now. It is not part of read_only because it ends: the live server asks again
    when the page is unlocked or restored (refresh_live_page_access) and then lets people edit. It
    reads the primary (BaseAPIView.use_read_replica is False), so a revoked membership is never
    granted from a lagging replica.

    A workspace wiki page (no project, ``docs/wiki.md``) answers ``project_id: null``: the live server then talks to
    the wiki endpoints instead of the project ones. Only a workspace admin or member of a workspace with the wiki
    switched on gets it, and only for a public page or their own; everything else is a 404 as above.
    """

    def get(self, request, slug, page_id):
        action = request.query_params.get("action")
        if action not in ("view", "edit"):
            return Response({"error": "action must be view or edit"}, status=status.HTTP_400_BAD_REQUEST)

        links = ProjectPage.objects.filter(
            page_id=page_id,
            workspace__slug=slug,
            deleted_at__isnull=True,
            page__deleted_at__isnull=True,
            project__deleted_at__isnull=True,
            project__project_projectmember__member=request.user,
            project__project_projectmember__is_active=True,
            project__project_projectmember__deleted_at__isnull=True,
        ).values_list(
            "project_id",
            "project__project_projectmember__role",
            "page__owned_by_id",
            "page__access",
            "page__is_locked",
            "page__archived_at",
        )

        read_only_link = None
        frozen = False
        for project_id, role, owner_id, access, is_locked, archived_at in links:
            frozen = is_locked or archived_at is not None
            is_owner = owner_id == request.user.id
            if not is_owner:
                if access == Page.PRIVATE_ACCESS:
                    continue
                if (
                    role == ROLE.GUEST.value
                    and not Project.objects.filter(pk=project_id, guest_view_all_features=True).exists()
                ):
                    continue
            # Guests may view pages they do not own but, like PATCH on the page, never edit them.
            read_only = not is_owner and role == ROLE.GUEST.value
            if action == "edit":
                if read_only:
                    continue
                return Response({"project_id": str(project_id)})
            if read_only:
                # a page linked to several projects: keep looking for a link that allows editing
                read_only_link = read_only_link or project_id
                continue
            return Response({"project_id": str(project_id), "read_only": False, "frozen": frozen})

        if read_only_link:
            return Response({"project_id": str(read_only_link), "read_only": True, "frozen": frozen})
        if self._may_open_wiki_page(request.user, slug, page_id):
            if action == "edit":
                return Response({"project_id": None})
            is_locked, archived_at = Page.objects.values_list("is_locked", "archived_at").get(pk=page_id)
            return Response({"project_id": None, "read_only": False, "frozen": is_locked or archived_at is not None})
        return Response({"error": "Page not found"}, status=status.HTTP_404_NOT_FOUND)

    def _may_open_wiki_page(self, user, slug, page_id):
        workspace = Workspace.objects.filter(slug=slug).first()
        if workspace is None or not is_workspace_feature_enabled(workspace, "wiki"):
            return False
        return can_use_wiki_page(user, workspace.id, page_id)
