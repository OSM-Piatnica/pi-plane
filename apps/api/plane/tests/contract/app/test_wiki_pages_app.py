# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Contract tests for the workspace wiki: pages without a project (G4)."""

from unittest import mock
from uuid import uuid4

import pytest
from rest_framework import status
from rest_framework.test import APIClient

from plane.db.models import (
    FileAsset,
    Page,
    PageVersion,
    Project,
    ProjectMember,
    ProjectPage,
    User,
    WorkspaceFeature,
    WorkspaceMember,
)
from plane.utils.wiki import MAX_WIKI_DEPTH

LIST_URL = "/api/workspaces/{slug}/wiki/pages/"
DETAIL_URL = "/api/workspaces/{slug}/wiki/pages/{page_id}/"
PROJECT_PAGES_URL = "/api/workspaces/{slug}/wiki/project-pages/"


def _url(workspace, page=None, suffix=""):
    if page is None:
        return LIST_URL.format(slug=workspace.slug)
    return DETAIL_URL.format(slug=workspace.slug, page_id=page.id) + suffix


def _user(workspace, role):
    unique = uuid4().hex[:8]
    user = User.objects.create(email=f"wiki-{role}-{unique}@plane.so", username=f"wiki_{role}_{unique}")
    WorkspaceMember.objects.create(workspace=workspace, member=user, role=role, is_active=True)
    return user


def _client(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def _wiki_page(workspace, owner, name="Page", parent=None, access=Page.PUBLIC_ACCESS, **extra):
    return Page.objects.create(
        workspace=workspace, owned_by=owner, name=name, parent=parent, access=access, is_global=True, **extra
    )


@pytest.fixture(autouse=True)
def no_background_tasks(mock_celery):
    """Creating, editing and soft deleting a page queue Celery tasks; the contract tests do not need a broker."""
    yield mock_celery


@pytest.fixture
def wiki_on(workspace):
    WorkspaceFeature.objects.create(workspace=workspace, key="wiki", is_enabled=True)


@pytest.fixture
def member(workspace):
    return _user(workspace, 15)


@pytest.fixture
def guest(workspace):
    return _user(workspace, 5)


@pytest.mark.contract
@pytest.mark.django_db
class TestAccess:
    def test_switched_off_by_default(self, session_client, workspace):
        assert session_client.get(_url(workspace)).status_code == status.HTTP_403_FORBIDDEN
        assert session_client.post(_url(workspace), {"name": "x"}, format="json").status_code == 403
        assert not Page.objects.filter(workspace=workspace).exists()

    @pytest.mark.usefixtures("wiki_on")
    def test_admin_and_member_may_use_it(self, session_client, workspace, member):
        assert session_client.get(_url(workspace)).status_code == status.HTTP_200_OK
        assert _client(member).get(_url(workspace)).status_code == status.HTTP_200_OK

    @pytest.mark.usefixtures("wiki_on")
    def test_guest_has_no_access_at_all(self, workspace, guest, create_user):
        page = _wiki_page(workspace, create_user)
        client = _client(guest)

        assert client.get(_url(workspace)).status_code == status.HTTP_403_FORBIDDEN
        assert client.post(_url(workspace), {"name": "x"}, format="json").status_code == status.HTTP_403_FORBIDDEN
        assert client.get(_url(workspace, page)).status_code == status.HTTP_403_FORBIDDEN
        assert client.get(PROJECT_PAGES_URL.format(slug=workspace.slug)).status_code == status.HTTP_403_FORBIDDEN

    @pytest.mark.usefixtures("wiki_on")
    def test_a_person_outside_the_workspace_has_no_access(self, workspace, create_user):
        stranger = User.objects.create(email=f"s-{uuid4().hex[:8]}@plane.so", username=uuid4().hex[:8])

        assert _client(stranger).get(_url(workspace)).status_code == status.HTTP_403_FORBIDDEN

    @pytest.mark.usefixtures("wiki_on")
    def test_another_workspace_does_not_see_the_pages(self, workspace, create_user, member):
        from plane.db.models import Workspace

        other = Workspace.objects.create(name="Other", owner=create_user, slug="other-wiki")
        WorkspaceMember.objects.create(workspace=other, member=create_user, role=20)
        WorkspaceFeature.objects.create(workspace=other, key="wiki", is_enabled=True)
        page = _wiki_page(workspace, create_user)
        client = _client(create_user)

        assert client.get(_url(other)).data == []
        assert client.get(DETAIL_URL.format(slug=other.slug, page_id=page.id)).status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.contract
@pytest.mark.django_db
@pytest.mark.usefixtures("wiki_on")
class TestCreateAndRead:
    def test_create_makes_a_workspace_page_owned_by_the_caller(self, session_client, workspace, create_user):
        response = session_client.post(_url(workspace), {"name": "Handbook", "access": 0}, format="json")

        assert response.status_code == status.HTTP_201_CREATED, response.data
        page = Page.objects.get(pk=response.data["id"])
        assert page.is_global is True
        assert page.owned_by_id == create_user.id
        assert page.workspace_id == workspace.id
        assert page.name == "Handbook"
        assert page.parent_id is None
        assert not ProjectPage.objects.filter(page=page).exists()
        assert response.data["project_ids"] == []

    def test_member_may_create(self, workspace, member):
        response = _client(member).post(_url(workspace), {"name": "Mine"}, format="json")

        assert response.status_code == status.HTTP_201_CREATED
        assert Page.objects.get(pk=response.data["id"]).owned_by_id == member.id

    def test_system_fields_cannot_be_set_on_create(self, session_client, workspace, create_user, member):
        response = session_client.post(
            _url(workspace),
            {
                "name": "x",
                "is_locked": True,
                "archived_at": "2020-01-01",
                "owned_by": str(member.id),
                "is_global": False,
            },
            format="json",
        )

        page = Page.objects.get(pk=response.data["id"])
        assert page.is_locked is False
        assert page.archived_at is None
        assert page.owned_by_id == create_user.id
        assert page.is_global is True

    def test_new_pages_are_appended_among_their_siblings(self, session_client, workspace):
        first = session_client.post(_url(workspace), {"name": "1"}, format="json").data
        second = session_client.post(_url(workspace), {"name": "2"}, format="json").data

        assert second["sort_order"] > first["sort_order"]
        assert [row["name"] for row in session_client.get(_url(workspace)).data] == ["1", "2"]

    def test_script_in_the_description_is_removed(self, session_client, workspace):
        response = session_client.post(
            _url(workspace), {"name": "x", "description_html": "<p>hi</p><script>alert(1)</script>"}, format="json"
        )

        assert "<script" not in Page.objects.get(pk=response.data["id"]).description_html

    def test_list_returns_the_workspace_pages_only(self, session_client, workspace, create_user):
        wiki = _wiki_page(workspace, create_user, "Wiki")
        project = Project.objects.create(name="P", identifier="WK", workspace=workspace)
        ProjectMember.objects.create(project=project, member=create_user, workspace=workspace, role=20)
        project_page = Page.objects.create(workspace=workspace, owned_by=create_user, name="In project", is_global=True)
        ProjectPage.objects.create(workspace=workspace, project=project, page=project_page)
        Page.objects.create(workspace=workspace, owned_by=create_user, name="Plain", is_global=False)

        rows = session_client.get(_url(workspace)).data

        assert [row["id"] for row in rows] == [str(wiki.id)]

    def test_private_pages_are_listed_for_their_owner_only(self, session_client, workspace, create_user, member):
        _wiki_page(workspace, member, "Private", access=Page.PRIVATE_ACCESS)
        _wiki_page(workspace, member, "Public")

        assert [r["name"] for r in session_client.get(_url(workspace)).data] == ["Public"]
        assert sorted(r["name"] for r in _client(member).get(_url(workspace)).data) == ["Private", "Public"]

    def test_private_page_looks_missing_to_others(self, session_client, workspace, member):
        page = _wiki_page(workspace, member, "Private", access=Page.PRIVATE_ACCESS)

        assert session_client.get(_url(workspace, page)).status_code == status.HTTP_404_NOT_FOUND
        assert session_client.patch(_url(workspace, page), {"name": "x"}, format="json").status_code == 404
        assert session_client.get(_url(workspace, page, "description/")).status_code == status.HTTP_404_NOT_FOUND
        assert session_client.post(_url(workspace, page, "archive/")).status_code == status.HTTP_404_NOT_FOUND
        assert _client(member).get(_url(workspace, page)).status_code == status.HTTP_200_OK

    def test_archived_pages_are_listed_on_request(self, session_client, workspace, create_user):
        live = _wiki_page(workspace, create_user, "Live")
        old = _wiki_page(workspace, create_user, "Old", archived_at="2026-01-01")

        assert [r["id"] for r in session_client.get(_url(workspace)).data] == [str(live.id)]
        assert [r["id"] for r in session_client.get(_url(workspace) + "?archived=true").data] == [str(old.id)]

    def test_soft_deleted_pages_are_gone(self, session_client, workspace, create_user):
        page = _wiki_page(workspace, create_user)
        page.delete()

        assert session_client.get(_url(workspace)).data == []
        assert session_client.get(_url(workspace, page)).status_code == status.HTTP_404_NOT_FOUND

    def test_detail_has_the_description(self, session_client, workspace, create_user):
        page = _wiki_page(workspace, create_user, description_html="<p>Hello</p>")

        response = session_client.get(_url(workspace, page))

        assert response.status_code == status.HTTP_200_OK
        assert response.data["description_html"] == "<p>Hello</p>"

    def test_project_page_endpoints_cannot_reach_a_workspace_page(self, session_client, workspace, create_user):
        project = Project.objects.create(name="P", identifier="WP", workspace=workspace)
        ProjectMember.objects.create(project=project, member=create_user, workspace=workspace, role=20)
        page = _wiki_page(workspace, create_user)

        response = session_client.get(f"/api/workspaces/{workspace.slug}/projects/{project.id}/pages/{page.id}/")

        assert response.status_code in (status.HTTP_403_FORBIDDEN, status.HTTP_404_NOT_FOUND)


@pytest.mark.contract
@pytest.mark.django_db
@pytest.mark.usefixtures("wiki_on")
class TestNesting:
    def test_create_under_a_parent(self, session_client, workspace, create_user):
        parent = _wiki_page(workspace, create_user, "Parent")

        response = session_client.post(_url(workspace), {"name": "Child", "parent": str(parent.id)}, format="json")

        assert response.status_code == status.HTTP_201_CREATED
        assert Page.objects.get(pk=response.data["id"]).parent_id == parent.id

    def test_parent_must_be_a_visible_workspace_page(self, session_client, workspace, create_user, member):
        private = _wiki_page(workspace, member, "Private", access=Page.PRIVATE_ACCESS)
        project = Project.objects.create(name="P", identifier="PRJ", workspace=workspace)
        project_page = Page.objects.create(workspace=workspace, owned_by=create_user, name="PP")
        ProjectPage.objects.create(workspace=workspace, project=project, page=project_page)

        for parent in (private.id, project_page.id, uuid4()):
            response = session_client.post(_url(workspace), {"name": "C", "parent": str(parent)}, format="json")
            assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_parent_cannot_be_archived(self, session_client, workspace, create_user):
        parent = _wiki_page(workspace, create_user, archived_at="2026-01-01")

        response = session_client.post(_url(workspace), {"name": "C", "parent": str(parent.id)}, format="json")

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_move_to_another_parent_and_back_to_the_root(self, session_client, workspace, create_user):
        a = _wiki_page(workspace, create_user, "A")
        b = _wiki_page(workspace, create_user, "B")
        child = _wiki_page(workspace, create_user, "C", parent=a)

        moved = session_client.patch(_url(workspace, child), {"parent": str(b.id)}, format="json")
        child.refresh_from_db()
        assert moved.status_code == status.HTTP_200_OK
        assert child.parent_id == b.id

        root = session_client.patch(_url(workspace, child), {"parent": None}, format="json")
        child.refresh_from_db()
        assert root.status_code == status.HTTP_200_OK
        assert child.parent_id is None

    def test_a_page_cannot_be_its_own_parent(self, session_client, workspace, create_user):
        page = _wiki_page(workspace, create_user)

        response = session_client.patch(_url(workspace, page), {"parent": str(page.id)}, format="json")

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        page.refresh_from_db()
        assert page.parent_id is None

    def test_a_page_cannot_go_under_its_own_descendant(self, session_client, workspace, create_user):
        a = _wiki_page(workspace, create_user, "A")
        b = _wiki_page(workspace, create_user, "B", parent=a)
        c = _wiki_page(workspace, create_user, "C", parent=b)

        for target in (b, c):
            response = session_client.patch(_url(workspace, a), {"parent": str(target.id)}, format="json")
            assert response.status_code == status.HTTP_400_BAD_REQUEST
        a.refresh_from_db()
        assert a.parent_id is None

    def test_nesting_is_limited(self, session_client, workspace, create_user):
        parent = None
        for level in range(MAX_WIKI_DEPTH):
            parent = _wiki_page(workspace, create_user, f"L{level}", parent=parent)

        response = session_client.post(_url(workspace), {"name": "too deep", "parent": str(parent.id)}, format="json")

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_children_follow_a_moved_page(self, session_client, workspace, create_user):
        a = _wiki_page(workspace, create_user, "A")
        b = _wiki_page(workspace, create_user, "B")
        child = _wiki_page(workspace, create_user, "C", parent=a)

        session_client.patch(_url(workspace, a), {"parent": str(b.id)}, format="json")

        child.refresh_from_db()
        assert child.parent_id == a.id

    def test_archiving_a_page_archives_its_subpages(self, session_client, workspace, create_user):
        a = _wiki_page(workspace, create_user, "A")
        child = _wiki_page(workspace, create_user, "B", parent=a)
        other = _wiki_page(workspace, create_user, "Other")

        response = session_client.post(_url(workspace, a, "archive/"))

        assert response.status_code == status.HTTP_200_OK
        a.refresh_from_db()
        child.refresh_from_db()
        other.refresh_from_db()
        assert a.archived_at is not None
        assert child.archived_at is not None
        assert other.archived_at is None

    def test_restoring_under_an_archived_parent_moves_the_page_to_the_root(
        self, session_client, workspace, create_user
    ):
        a = _wiki_page(workspace, create_user, "A")
        child = _wiki_page(workspace, create_user, "B", parent=a)
        session_client.post(_url(workspace, a, "archive/"))

        response = session_client.delete(_url(workspace, child, "archive/"))

        assert response.status_code == status.HTTP_204_NO_CONTENT
        child.refresh_from_db()
        a.refresh_from_db()
        assert child.archived_at is None
        assert child.parent_id is None
        assert a.archived_at is not None


@pytest.mark.contract
@pytest.mark.django_db
@pytest.mark.usefixtures("wiki_on")
class TestEditRules:
    def test_rename_and_logo(self, session_client, workspace, create_user):
        page = _wiki_page(workspace, create_user)

        response = session_client.patch(
            _url(workspace, page), {"name": "Renamed", "logo_props": {"in_use": "emoji"}}, format="json"
        )

        assert response.status_code == status.HTTP_200_OK
        page.refresh_from_db()
        assert page.name == "Renamed"
        assert page.logo_props == {"in_use": "emoji"}

    def test_member_edits_a_public_page_of_someone_else(self, workspace, create_user, member):
        page = _wiki_page(workspace, create_user)

        response = _client(member).patch(_url(workspace, page), {"name": "By member"}, format="json")

        assert response.status_code == status.HTTP_200_OK
        page.refresh_from_db()
        assert page.name == "By member"
        assert page.owned_by_id == create_user.id

    def test_system_fields_are_ignored_on_patch(self, session_client, workspace, create_user, member):
        page = _wiki_page(workspace, create_user)

        session_client.patch(
            _url(workspace, page),
            {"is_locked": True, "archived_at": "2020-01-01", "owned_by": str(member.id), "is_global": False},
            format="json",
        )

        page.refresh_from_db()
        assert page.is_locked is False
        assert page.archived_at is None
        assert page.owned_by_id == create_user.id
        assert page.is_global is True

    def test_patch_does_not_touch_the_description(self, session_client, workspace, create_user):
        page = _wiki_page(workspace, create_user, description_html="<p>Live text</p>")

        session_client.patch(_url(workspace, page), {"description_html": "<p>Stale</p>"}, format="json")

        page.refresh_from_db()
        assert page.description_html == "<p>Live text</p>"

    def test_locked_page_cannot_be_edited(self, session_client, workspace, create_user):
        page = _wiki_page(workspace, create_user, is_locked=True)

        response = session_client.patch(_url(workspace, page), {"name": "x"}, format="json")

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_archived_page_cannot_be_edited(self, session_client, workspace, create_user):
        page = _wiki_page(workspace, create_user, archived_at="2026-01-01")

        response = session_client.patch(_url(workspace, page), {"name": "x"}, format="json")

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_only_the_owner_changes_access(self, workspace, create_user, member):
        page = _wiki_page(workspace, create_user)

        by_member = _client(member).post(_url(workspace, page, "access/"), {"access": 1}, format="json")
        by_patch = _client(member).patch(_url(workspace, page), {"access": 1}, format="json")
        by_owner = _client(create_user).post(_url(workspace, page, "access/"), {"access": 1}, format="json")

        assert by_member.status_code == status.HTTP_400_BAD_REQUEST
        assert by_patch.status_code == status.HTTP_400_BAD_REQUEST
        assert by_owner.status_code == status.HTTP_204_NO_CONTENT
        page.refresh_from_db()
        assert page.access == Page.PRIVATE_ACCESS

    def test_a_page_made_private_disappears_for_others(self, workspace, create_user, member):
        page = _wiki_page(workspace, member)
        _client(member).post(_url(workspace, page, "access/"), {"access": 1}, format="json")

        assert _client(create_user).get(_url(workspace, page)).status_code == status.HTTP_404_NOT_FOUND

    def test_invalid_access_is_rejected(self, session_client, workspace, create_user):
        page = _wiki_page(workspace, create_user)

        assert session_client.post(_url(workspace, page, "access/"), {"access": 7}, format="json").status_code == 400

    def test_lock_is_for_the_owner_or_a_workspace_admin(self, workspace, create_user, member):
        page = _wiki_page(workspace, member)
        other_member = _user(workspace, 15)

        denied = _client(other_member).post(_url(workspace, page, "lock/"))
        by_owner = _client(member).post(_url(workspace, page, "lock/"))
        page.refresh_from_db()
        assert denied.status_code == status.HTTP_403_FORBIDDEN
        assert by_owner.status_code == status.HTTP_204_NO_CONTENT
        assert page.is_locked is True

        by_admin = _client(create_user).delete(_url(workspace, page, "lock/"))
        page.refresh_from_db()
        assert by_admin.status_code == status.HTTP_204_NO_CONTENT
        assert page.is_locked is False

    def test_archive_and_delete_are_for_the_owner_or_a_workspace_admin(self, workspace, create_user, member):
        page = _wiki_page(workspace, create_user)

        denied = _client(member).post(_url(workspace, page, "archive/"))
        by_admin = _client(create_user).post(_url(workspace, page, "archive/"))

        assert denied.status_code == status.HTTP_403_FORBIDDEN
        assert by_admin.status_code == status.HTTP_200_OK
        assert _client(member).delete(_url(workspace, page)).status_code == status.HTTP_403_FORBIDDEN
        assert Page.objects.filter(pk=page.id).exists()

    def test_delete_needs_an_archived_page(self, session_client, workspace, create_user):
        page = _wiki_page(workspace, create_user)

        response = session_client.delete(_url(workspace, page))

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert Page.objects.filter(pk=page.id).exists()

    def test_delete_moves_the_subpages_up(self, session_client, workspace, create_user):
        top = _wiki_page(workspace, create_user, "Top")
        middle = _wiki_page(workspace, create_user, "Middle", parent=top, archived_at="2026-01-01")
        leaf = _wiki_page(workspace, create_user, "Leaf", parent=middle)

        response = session_client.delete(_url(workspace, middle))

        assert response.status_code == status.HTTP_204_NO_CONTENT
        assert not Page.objects.filter(pk=middle.id).exists()
        leaf.refresh_from_db()
        assert leaf.parent_id == top.id


@pytest.mark.contract
@pytest.mark.django_db
@pytest.mark.usefixtures("wiki_on")
class TestDescriptionAndVersions:
    def test_description_is_read_as_binary(self, session_client, workspace, create_user):
        page = _wiki_page(workspace, create_user)
        Page.objects.filter(pk=page.pk).update(description_binary=b"abc")

        response = session_client.get(_url(workspace, page, "description/"))

        assert response.status_code == status.HTTP_200_OK
        assert b"".join(response.streaming_content) == b"abc"

    def test_description_is_saved_and_versioned(self, session_client, workspace, create_user):
        page = _wiki_page(workspace, create_user)

        response = session_client.patch(
            _url(workspace, page, "description/"), {"description_html": "<p>New</p>"}, format="json"
        )

        assert response.status_code == status.HTTP_200_OK
        page.refresh_from_db()
        assert page.description_html == "<p>New</p>"

    def test_locked_and_archived_pages_refuse_the_description(self, session_client, workspace, create_user):
        locked = _wiki_page(workspace, create_user, is_locked=True)
        archived = _wiki_page(workspace, create_user, archived_at="2026-01-01")

        for page in (locked, archived):
            response = session_client.patch(
                _url(workspace, page, "description/"), {"description_html": "<p>x</p>"}, format="json"
            )
            assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_versions_of_a_visible_page_are_listed(self, session_client, workspace, create_user):
        page = _wiki_page(workspace, create_user)
        version = PageVersion.objects.create(
            page=page, workspace=workspace, owned_by=create_user, description_html="<p>v</p>"
        )

        listing = session_client.get(_url(workspace, page, "versions/"))
        detail = session_client.get(_url(workspace, page, f"versions/{version.id}/"))

        assert listing.status_code == status.HTTP_200_OK
        assert [row["id"] for row in listing.data] == [version.id]
        assert detail.status_code == status.HTTP_200_OK
        assert detail.data["description_html"] == "<p>v</p>"

    def test_versions_of_a_private_page_are_hidden(self, session_client, workspace, member):
        page = _wiki_page(workspace, member, access=Page.PRIVATE_ACCESS)
        version = PageVersion.objects.create(page=page, workspace=workspace, owned_by=member)

        assert session_client.get(_url(workspace, page, "versions/")).status_code == status.HTTP_404_NOT_FOUND
        response = session_client.get(_url(workspace, page, f"versions/{version.id}/"))
        assert response.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.contract
@pytest.mark.django_db
@pytest.mark.usefixtures("wiki_on")
class TestProjectPagesSection:
    def _setup(self, workspace, owner):
        project = Project.objects.create(name="Alpha", identifier="ALP", workspace=workspace)
        hidden = Project.objects.create(name="Hidden", identifier="HID", workspace=workspace)
        page = Page.objects.create(workspace=workspace, owned_by=owner, name="Alpha page")
        ProjectPage.objects.create(workspace=workspace, project=project, page=page)
        secret = Page.objects.create(workspace=workspace, owned_by=owner, name="Hidden page")
        ProjectPage.objects.create(workspace=workspace, project=hidden, page=secret)
        return project, hidden, page, secret

    def test_lists_pages_of_the_projects_the_person_belongs_to(self, workspace, create_user, member):
        project, hidden, page, secret = self._setup(workspace, create_user)
        ProjectMember.objects.create(project=project, member=member, workspace=workspace, role=15)

        response = _client(member).get(PROJECT_PAGES_URL.format(slug=workspace.slug))

        assert response.status_code == status.HTTP_200_OK
        assert [group["project"]["id"] for group in response.data] == [project.id]
        assert [row["id"] for row in response.data[0]["pages"]] == [page.id]
        assert str(secret.id) not in str(response.data)
        assert "Hidden" not in str(response.data)

    def test_a_person_in_no_project_sees_nothing(self, workspace, create_user, member):
        self._setup(workspace, create_user)

        assert _client(member).get(PROJECT_PAGES_URL.format(slug=workspace.slug)).data == []

    def test_a_workspace_admin_outside_a_project_does_not_see_its_pages(self, session_client, workspace, member):
        self._setup(workspace, member)

        assert session_client.get(PROJECT_PAGES_URL.format(slug=workspace.slug)).data == []

    def test_a_removed_project_member_loses_the_pages(self, workspace, create_user, member):
        project, _, _, _ = self._setup(workspace, create_user)
        ProjectMember.objects.create(project=project, member=member, workspace=workspace, role=15, is_active=False)

        assert _client(member).get(PROJECT_PAGES_URL.format(slug=workspace.slug)).data == []

    def test_private_archived_and_deleted_pages_are_left_out(self, workspace, create_user, member):
        project, _, page, _ = self._setup(workspace, create_user)
        ProjectMember.objects.create(project=project, member=member, workspace=workspace, role=15)
        private = Page.objects.create(workspace=workspace, owned_by=create_user, name="P", access=Page.PRIVATE_ACCESS)
        archived = Page.objects.create(workspace=workspace, owned_by=create_user, name="A", archived_at="2026-01-01")
        gone = Page.objects.create(workspace=workspace, owned_by=create_user, name="G")
        for extra in (private, archived, gone):
            ProjectPage.objects.create(workspace=workspace, project=project, page=extra)
        gone.delete()
        own_private = Page.objects.create(workspace=workspace, owned_by=member, name="Mine", access=Page.PRIVATE_ACCESS)
        ProjectPage.objects.create(workspace=workspace, project=project, page=own_private)

        response = _client(member).get(PROJECT_PAGES_URL.format(slug=workspace.slug))

        assert sorted(row["name"] for row in response.data[0]["pages"]) == ["Alpha page", "Mine"]

    def test_an_archived_project_is_left_out(self, workspace, create_user, member):
        project, _, _, _ = self._setup(workspace, create_user)
        ProjectMember.objects.create(project=project, member=member, workspace=workspace, role=15)
        Project.objects.filter(pk=project.pk).update(archived_at="2026-01-01T00:00:00Z")

        assert _client(member).get(PROJECT_PAGES_URL.format(slug=workspace.slug)).data == []

    def test_a_project_guest_sees_only_their_own_pages_unless_the_project_opens_up(
        self, workspace, create_user, member
    ):
        project, _, page, _ = self._setup(workspace, create_user)
        # a workspace member who is only a guest of this project
        ProjectMember.objects.create(project=project, member=member, workspace=workspace, role=5)
        own = Page.objects.create(workspace=workspace, owned_by=member, name="Own")
        ProjectPage.objects.create(workspace=workspace, project=project, page=own)
        url = PROJECT_PAGES_URL.format(slug=workspace.slug)

        assert [row["name"] for row in _client(member).get(url).data[0]["pages"]] == ["Own"]

        Project.objects.filter(pk=project.pk).update(guest_view_all_features=True)

        assert sorted(row["name"] for row in _client(member).get(url).data[0]["pages"]) == ["Alpha page", "Own"]

    def test_workspace_pages_are_not_in_the_project_section(self, workspace, create_user, member):
        project, _, _, _ = self._setup(workspace, create_user)
        ProjectMember.objects.create(project=project, member=member, workspace=workspace, role=15)
        _wiki_page(workspace, create_user, "Workspace page")

        names = [
            row["name"] for row in _client(member).get(PROJECT_PAGES_URL.format(slug=workspace.slug)).data[0]["pages"]
        ]

        assert "Workspace page" not in names

    def test_a_page_in_two_projects_is_listed_under_each(self, workspace, create_user, member):
        project, hidden, page, _ = self._setup(workspace, create_user)
        ProjectMember.objects.create(project=project, member=member, workspace=workspace, role=15)
        ProjectMember.objects.create(project=hidden, member=member, workspace=workspace, role=15)
        ProjectPage.objects.create(workspace=workspace, project=hidden, page=page)

        response = _client(member).get(PROJECT_PAGES_URL.format(slug=workspace.slug))

        assert [group["project"]["name"] for group in response.data] == ["Alpha", "Hidden"]
        assert page.id in [row["id"] for row in response.data[1]["pages"]]


@pytest.mark.contract
@pytest.mark.django_db
class TestLiveAccessForWorkspacePages:
    def _url(self, workspace, page, action="view"):
        return f"/api/workspaces/{workspace.slug}/pages/{page.id}/live-access/?action={action}"

    @pytest.mark.usefixtures("wiki_on")
    def test_member_gets_a_null_project(self, workspace, create_user, member):
        page = _wiki_page(workspace, create_user)

        view = _client(member).get(self._url(workspace, page))
        edit = _client(member).get(self._url(workspace, page, "edit"))

        assert view.status_code == status.HTTP_200_OK
        assert view.json() == {"project_id": None, "read_only": False}
        assert edit.json() == {"project_id": None}

    @pytest.mark.usefixtures("wiki_on")
    def test_guest_is_denied(self, workspace, create_user, guest):
        page = _wiki_page(workspace, create_user)

        assert _client(guest).get(self._url(workspace, page)).status_code == status.HTTP_404_NOT_FOUND

    @pytest.mark.usefixtures("wiki_on")
    def test_private_page_of_someone_else_is_denied(self, session_client, workspace, member):
        page = _wiki_page(workspace, member, access=Page.PRIVATE_ACCESS)

        assert session_client.get(self._url(workspace, page)).status_code == status.HTTP_404_NOT_FOUND
        assert _client(member).get(self._url(workspace, page)).status_code == status.HTTP_200_OK

    def test_switched_off_wiki_is_denied(self, session_client, workspace, create_user):
        page = _wiki_page(workspace, create_user)

        assert session_client.get(self._url(workspace, page)).status_code == status.HTTP_404_NOT_FOUND

    @pytest.mark.usefixtures("wiki_on")
    def test_person_outside_the_workspace_is_denied(self, workspace, create_user):
        page = _wiki_page(workspace, create_user)
        stranger = User.objects.create(email=f"x-{uuid4().hex[:8]}@plane.so", username=uuid4().hex[:8])

        assert _client(stranger).get(self._url(workspace, page)).status_code == status.HTTP_404_NOT_FOUND

    @pytest.mark.usefixtures("wiki_on")
    def test_soft_deleted_page_is_denied(self, session_client, workspace, create_user):
        page = _wiki_page(workspace, create_user)
        page.delete()

        assert session_client.get(self._url(workspace, page)).status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.contract
@pytest.mark.django_db
class TestImagesInWorkspacePages:
    def _upload(self, client, workspace, page):
        with mock.patch("plane.app.views.asset.v2.get_storage") as storage:
            storage.return_value.generate_presigned_post.return_value = {"url": "u", "fields": {}}
            return client.post(
                f"/api/assets/v2/workspaces/{workspace.slug}/",
                {
                    "name": "a.png",
                    "type": "image/png",
                    "size": 100,
                    "entity_type": FileAsset.EntityTypeContext.PAGE_DESCRIPTION,
                    "entity_identifier": str(page.id),
                },
                format="json",
            )

    def test_member_can_upload_an_image_into_a_public_page(self, workspace, create_user, member):
        page = _wiki_page(workspace, create_user)

        response = self._upload(_client(member), workspace, page)

        assert response.status_code == status.HTTP_200_OK, response.data
        asset = FileAsset.objects.get(page_id=page.id)
        assert asset.project_id is None

    def test_guest_cannot(self, workspace, create_user, guest):
        page = _wiki_page(workspace, create_user)

        response = self._upload(_client(guest), workspace, page)

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert not FileAsset.objects.filter(page_id=page.id).exists()

    def test_nobody_uploads_into_the_private_page_of_someone_else(self, session_client, workspace, member):
        page = _wiki_page(workspace, member, access=Page.PRIVATE_ACCESS)

        response = self._upload(session_client, workspace, page)

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert not FileAsset.objects.filter(page_id=page.id).exists()
