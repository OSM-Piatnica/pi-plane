# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The workspace wiki: pages that belong to the workspace, not to a project (``docs/wiki.md``).

Workspace admins and members read and write them, guests have no access. Everything answers only while a workspace
admin has switched the ``wiki`` feature on. The rules of who sees and manages a page are in ``plane.utils.wiki``;
the project page endpoints cannot reach these pages and these endpoints cannot reach project pages.
"""

# Python imports
import json
from datetime import datetime

# Django imports
from django.core.serializers.json import DjangoJSONEncoder
from django.db.models import F, Max, Q
from django.http import StreamingHttpResponse

# Third party imports
from rest_framework import status
from rest_framework.permissions import BasePermission
from rest_framework.response import Response

# Module imports
from plane.app.permissions import ROLE, WorkSpaceAdminPermission
from plane.app.serializers import PageVersionSerializer
from plane.app.serializers.page import PageBinaryUpdateSerializer, PageVersionDetailSerializer
from plane.app.serializers.wiki import WikiPageDetailSerializer, WikiPageSerializer, WikiPageWriteSerializer
from plane.bgtasks.page_transaction_task import page_transaction
from plane.bgtasks.page_version_task import track_page_version
from plane.db.models import Page, PageVersion, ProjectPage, Workspace
from plane.utils.error_codes import ERROR_CODES
from plane.utils.user_groups import is_workspace_admin
from plane.utils.wiki import (
    MOVE_CYCLE,
    MOVE_SELF,
    can_manage,
    find_move_problem,
    visible_workspace_pages,
    workspace_pages,
)
from plane.utils.workspace_features import is_workspace_feature_enabled

from ..base import BaseAPIView
from .base import unarchive_archive_page_and_descendants
from plane.utils.live_access import refresh_live_page_access

# The most pages of one project the wiki sidebar lists
MAX_PROJECT_PAGES = 200
# Spacing between the sort orders of sibling pages, so a page can be put between two others later
SORT_ORDER_STEP = 10000.0

PAGE_LOCKED = "Page is locked."
PAGE_ARCHIVED = "Page is archived."
NOT_ALLOWED = "Only the owner or a workspace admin can do this."
NOT_FOUND = "Page not found."


def _error(message, code=status.HTTP_400_BAD_REQUEST):
    return Response({"error": message}, status=code)


class WikiSwitchedOn(BasePermission):
    """The wiki is switched on for the workspace (``WorkspaceFeature``, key ``wiki``)."""

    message = "The wiki is switched off in this workspace."

    def has_permission(self, request, view):
        workspace = Workspace.objects.filter(slug=view.workspace_slug).first()
        return workspace is not None and is_workspace_feature_enabled(workspace, "wiki")


class _WikiView(BaseAPIView):
    permission_classes = [WorkSpaceAdminPermission, WikiSwitchedOn]

    def _workspace(self, slug):
        return Workspace.objects.get(slug=slug)

    def _page(self, workspace, user, page_id):
        """The workspace page ``user`` may see, or None. A page they may not see looks the same as a missing one."""
        return visible_workspace_pages(workspace.id, user).filter(pk=page_id).first()

    def _parent_map(self, workspace):
        return dict(workspace_pages(workspace.id).values_list("id", "parent_id"))

    def _next_sort_order(self, workspace, parent_id):
        top = workspace_pages(workspace.id).filter(parent_id=parent_id).aggregate(top=Max("sort_order"))["top"]
        return SORT_ORDER_STEP if top is None else top + SORT_ORDER_STEP

    def _parent_problem(self, workspace, user, page_id, parent_id):
        """The message when ``page_id`` (None: a new page) may not go under ``parent_id``, else None."""
        if parent_id is None:
            return None
        parent = self._page(workspace, user, parent_id)
        if parent is None:
            return "Parent page not found."
        if parent.archived_at is not None:
            return "A page cannot go under an archived page."
        parent_of = self._parent_map(workspace)
        if page_id is None:
            # a new page: an id that nothing points at yet
            page_id = "new"
            parent_of[page_id] = parent_id
        problem = find_move_problem(parent_of, page_id, parent_id)
        if problem == MOVE_SELF:
            return "A page cannot be its own parent."
        if problem == MOVE_CYCLE:
            return "A page cannot go under one of its own subpages."
        if problem:
            return "The pages are nested too deeply."
        return None


class WikiPageListEndpoint(_WikiView):
    def get(self, request, slug):
        workspace = self._workspace(slug)
        archived = request.GET.get("archived", "false").lower() == "true"
        queryset = visible_workspace_pages(workspace.id, request.user)
        queryset = queryset.filter(archived_at__isnull=not archived).order_by("sort_order", "created_at", "id")
        return Response(WikiPageSerializer(queryset, many=True).data, status=status.HTTP_200_OK)

    def post(self, request, slug):
        workspace = self._workspace(slug)
        serializer = WikiPageWriteSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        data = serializer.validated_data
        parent_id = data.get("parent")
        problem = self._parent_problem(workspace, request.user, None, parent_id)
        if problem:
            return _error(problem)
        page = Page.objects.create(
            workspace=workspace,
            owned_by=request.user,
            is_global=True,
            name=data.get("name", ""),
            parent_id=parent_id,
            access=data.get("access", Page.PUBLIC_ACCESS),
            color=data.get("color", ""),
            logo_props=data.get("logo_props", {}),
            description_html=data.get("description_html", "<p></p>"),
            sort_order=data.get("sort_order", self._next_sort_order(workspace, parent_id)),
        )
        page_transaction.delay(
            new_description_html=page.description_html,
            old_description_html=None,
            page_id=page.id,
        )
        return Response(WikiPageDetailSerializer(page).data, status=status.HTTP_201_CREATED)


class WikiPageDetailEndpoint(_WikiView):
    def get(self, request, slug, page_id):
        workspace = self._workspace(slug)
        page = self._page(workspace, request.user, page_id)
        if page is None:
            return _error(NOT_FOUND, status.HTTP_404_NOT_FOUND)
        return Response(WikiPageDetailSerializer(page).data, status=status.HTTP_200_OK)

    def patch(self, request, slug, page_id):
        workspace = self._workspace(slug)
        page = self._page(workspace, request.user, page_id)
        if page is None:
            return _error(NOT_FOUND, status.HTTP_404_NOT_FOUND)
        if page.is_locked:
            return _error(PAGE_LOCKED)
        if page.archived_at is not None:
            return _error(PAGE_ARCHIVED)
        serializer = WikiPageWriteSerializer(data=request.data, partial=True)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        data = dict(serializer.validated_data)
        # the text changes through the description endpoint (live editing); a stale copy here would overwrite it
        data.pop("description_html", None)
        if "access" in data and data["access"] != page.access and page.owned_by_id != request.user.id:
            return _error("Access cannot be updated since this page is owned by someone else.")
        if "parent" in data and data["parent"] != page.parent_id:
            problem = self._parent_problem(workspace, request.user, page.id, data["parent"])
            if problem:
                return _error(problem)
            if "sort_order" not in data:
                data["sort_order"] = self._next_sort_order(workspace, data["parent"])
        for field, value in data.items():
            setattr(page, "parent_id" if field == "parent" else field, value)
        page.save()
        return Response(WikiPageDetailSerializer(page).data, status=status.HTTP_200_OK)

    def delete(self, request, slug, page_id):
        workspace = self._workspace(slug)
        page = self._page(workspace, request.user, page_id)
        if page is None:
            return _error(NOT_FOUND, status.HTTP_404_NOT_FOUND)
        if page.archived_at is None:
            return _error("The page should be archived before deleting.")
        if not can_manage(page.owned_by_id, request.user.id, is_workspace_admin(request.user, workspace.id)):
            return _error(NOT_ALLOWED, status.HTTP_403_FORBIDDEN)
        # the subpages move up one level instead of being lost with the page
        workspace_pages(workspace.id).filter(parent_id=page.id).update(parent_id=page.parent_id)
        page.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class WikiPageArchiveEndpoint(_WikiView):
    def _manageable_page(self, request, slug, page_id):
        workspace = self._workspace(slug)
        page = self._page(workspace, request.user, page_id)
        if page is None:
            return None, _error(NOT_FOUND, status.HTTP_404_NOT_FOUND)
        if not can_manage(page.owned_by_id, request.user.id, is_workspace_admin(request.user, workspace.id)):
            return None, _error(NOT_ALLOWED, status.HTTP_403_FORBIDDEN)
        return page, None

    def post(self, request, slug, page_id):
        page, failure = self._manageable_page(request, slug, page_id)
        if failure:
            return failure
        archived_at = datetime.now()
        unarchive_archive_page_and_descendants(page.id, archived_at)
        return Response({"archived_at": str(archived_at)}, status=status.HTTP_200_OK)

    def delete(self, request, slug, page_id):
        page, failure = self._manageable_page(request, slug, page_id)
        if failure:
            return failure
        # a page restored while its parent stays archived goes to the root instead of under a hidden page
        if page.parent_id and page.parent.archived_at:
            page.parent = None
            page.save(update_fields=["parent"])
        unarchive_archive_page_and_descendants(page.id, None)
        return Response(status=status.HTTP_204_NO_CONTENT)


class WikiPageLockEndpoint(_WikiView):
    def _set(self, request, slug, page_id, locked):
        workspace = self._workspace(slug)
        page = self._page(workspace, request.user, page_id)
        if page is None:
            return _error(NOT_FOUND, status.HTTP_404_NOT_FOUND)
        if not can_manage(page.owned_by_id, request.user.id, is_workspace_admin(request.user, workspace.id)):
            return _error(NOT_ALLOWED, status.HTTP_403_FORBIDDEN)
        page.is_locked = locked
        page.save(update_fields=["is_locked", "updated_at"])
        refresh_live_page_access(page.id)
        return Response(status=status.HTTP_204_NO_CONTENT)

    def post(self, request, slug, page_id):
        return self._set(request, slug, page_id, True)

    def delete(self, request, slug, page_id):
        return self._set(request, slug, page_id, False)


class WikiPageAccessEndpoint(_WikiView):
    def post(self, request, slug, page_id):
        workspace = self._workspace(slug)
        page = self._page(workspace, request.user, page_id)
        if page is None:
            return _error(NOT_FOUND, status.HTTP_404_NOT_FOUND)
        access = request.data.get("access")
        if access not in (Page.PUBLIC_ACCESS, Page.PRIVATE_ACCESS):
            return _error("access must be 0 (public) or 1 (private).")
        if page.owned_by_id != request.user.id:
            return _error("Access cannot be updated since this page is owned by someone else.")
        page.access = access
        page.save(update_fields=["access", "updated_at"])
        return Response(status=status.HTTP_204_NO_CONTENT)


class WikiPageDescriptionEndpoint(_WikiView):
    """The collaborative document of the page: the live server reads and stores it with the user's own cookie."""

    def get(self, request, slug, page_id):
        workspace = self._workspace(slug)
        page = self._page(workspace, request.user, page_id)
        if page is None:
            return _error(NOT_FOUND, status.HTTP_404_NOT_FOUND)
        binary_data = page.description_binary

        def stream_data():
            yield binary_data if binary_data else b""

        response = StreamingHttpResponse(stream_data(), content_type="application/octet-stream")
        response["Content-Disposition"] = 'attachment; filename="page_description.bin"'
        return response

    def patch(self, request, slug, page_id):
        workspace = self._workspace(slug)
        page = self._page(workspace, request.user, page_id)
        if page is None:
            return _error(NOT_FOUND, status.HTTP_404_NOT_FOUND)
        if page.is_locked:
            return Response(
                {"error_code": ERROR_CODES["PAGE_LOCKED"], "error_message": "PAGE_LOCKED"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if page.archived_at:
            return Response(
                {"error_code": ERROR_CODES["PAGE_ARCHIVED"], "error_message": "PAGE_ARCHIVED"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        old_description_html = page.description_html
        existing_instance = json.dumps({"description_html": old_description_html}, cls=DjangoJSONEncoder)
        serializer = PageBinaryUpdateSerializer(page, data=request.data, partial=True)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        serializer.save()
        if request.data.get("description_html"):
            page_transaction.delay(
                new_description_html=request.data.get("description_html", "<p></p>"),
                old_description_html=old_description_html,
                page_id=page_id,
            )
        track_page_version.delay(page_id=page_id, existing_instance=existing_instance, user_id=request.user.id)
        return Response({"message": "Updated successfully"})


class WikiPageVersionEndpoint(_WikiView):
    def get(self, request, slug, page_id, pk=None):
        workspace = self._workspace(slug)
        page = self._page(workspace, request.user, page_id)
        if page is None:
            return _error(NOT_FOUND, status.HTTP_404_NOT_FOUND)
        versions = PageVersion.objects.filter(workspace=workspace, page_id=page.id)
        if pk:
            version = versions.filter(pk=pk).first()
            if version is None:
                return _error("Version not found.", status.HTTP_404_NOT_FOUND)
            return Response(PageVersionDetailSerializer(version).data, status=status.HTTP_200_OK)
        return Response(PageVersionSerializer(versions, many=True).data, status=status.HTTP_200_OK)


class WikiProjectPagesEndpoint(_WikiView):
    """The project pages the person may open, grouped by project: the "Projects" section of the wiki sidebar.

    The same rules as the project page list: an active member of an unarchived project; a private page only for its
    owner; a project guest (a workspace member can still be a guest of one project) only their own pages unless the
    project lets guests see everything. Archived pages are left out. Each project lists at most
    ``MAX_PROJECT_PAGES`` pages (``has_more`` says so).
    """

    def get(self, request, slug):
        workspace = self._workspace(slug)
        user = request.user
        links = (
            ProjectPage.objects.filter(
                workspace=workspace,
                deleted_at__isnull=True,
                page__deleted_at__isnull=True,
                page__archived_at__isnull=True,
                project__deleted_at__isnull=True,
                project__archived_at__isnull=True,
                project__project_projectmember__member=user,
                project__project_projectmember__is_active=True,
                project__project_projectmember__deleted_at__isnull=True,
            )
            .filter(Q(page__owned_by=user) | Q(page__access=Page.PUBLIC_ACCESS))
            .annotate(
                page_name=F("page__name"),
                page_parent=F("page__parent_id"),
                page_access=F("page__access"),
                page_logo=F("page__logo_props"),
                page_sort=F("page__sort_order"),
                page_created=F("page__created_at"),
            )
            .order_by("project__name", "project_id", "page_sort", "page_created", "page_id")
            .values(
                "project_id",
                "project__name",
                "project__identifier",
                "project__logo_props",
                "project__guest_view_all_features",
                "project__project_projectmember__role",
                "page__owned_by_id",
                "page_id",
                "page_name",
                "page_parent",
                "page_access",
                "page_logo",
            )
        )
        groups = {}
        for link in links:
            # a project guest sees only their own pages unless the project lets guests see everything
            if (
                link["project__project_projectmember__role"] == ROLE.GUEST.value
                and not link["project__guest_view_all_features"]
                and link["page__owned_by_id"] != user.id
            ):
                continue
            group = groups.get(link["project_id"])
            if group is None:
                group = groups[link["project_id"]] = {
                    "project": {
                        "id": link["project_id"],
                        "name": link["project__name"],
                        "identifier": link["project__identifier"],
                        "logo_props": link["project__logo_props"],
                    },
                    "pages": [],
                    "has_more": False,
                }
            if len(group["pages"]) >= MAX_PROJECT_PAGES:
                group["has_more"] = True
                continue
            group["pages"].append(
                {
                    "id": link["page_id"],
                    "name": link["page_name"],
                    "parent": link["page_parent"],
                    "access": link["page_access"],
                    "logo_props": link["page_logo"],
                }
            )
        return Response(list(groups.values()), status=status.HTTP_200_OK)
