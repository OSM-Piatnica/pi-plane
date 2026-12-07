# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""
SharePoint files as ordinary work item attachments (B5): availability, uploading to SharePoint, browsing the
project's library, linking an existing file, the mixed attachment list, download, and removal.

Microsoft Graph is played by the fake library of the document store tests (``FakeLibrary``, extended with folder
listings) under the real client, so the views use the client as in production while nothing reaches a network. The
answers follow Microsoft's documentation; none of this has been run against a real tenant (B1).
"""

from types import SimpleNamespace
from unittest import mock

import httpx
import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from plane.db.models import (
    Document,
    DocumentLibrary,
    DocumentVersion,
    FileAsset,
    Issue,
    Project,
    ProjectDocumentSettings,
    ProjectMember,
    State,
    User,
    WorkspaceMember,
)
from plane.db.models.document import DOCUMENT_ATTACHMENT_SOURCE
from plane.tests.unit.utils.test_document_store_sharepoint import DRIVE_ID, SP, FakeLibrary
from plane.utils.sharepoint import config as sharepoint_config
from plane.utils.sharepoint.client import SharePointClient
from plane.utils.sharepoint.config import SharePointSettings

ADMIN, MEMBER, GUEST = 20, 15, 5
TENANT = "72f988bf-86f1-41af-91ab-2d7cd011db47"
CLIENT_ID = "6731de76-14a6-49ae-97bc-6eba6914391e"
SITE_ID = "contoso.sharepoint.com,2c712604-1370-44e7-a1f5-426573fda7b9,2d2244c3-251a-49ea-93a8-39e1c3a060fe"
DRIVE_URL = f"{SP}/sites/Projects/Shared%20Documents"
PDF = b"%PDF-1.7 artwork v1"


class Graph(FakeLibrary):
    """The fake library, plus folders and their listings."""

    def __init__(self):
        super().__init__()
        self.folders = set()

    def add_file(self, path, content=PDF):
        item_id = f"01ITEM{len(self.items) + 1:04d}"
        self.items[item_id] = {"path": path, "versions": [content], "meta": 1}
        return item_id

    def _entry(self, item_id):
        data = self._item_json(item_id)
        data["name"] = self.items[item_id]["path"].rsplit("/", 1)[-1]
        return data

    def __call__(self, request: httpx.Request):
        if request.url.host == "graph.microsoft.com":
            route = request.url.path.removeprefix("/v1.0")
            from urllib.parse import unquote

            route = unquote(route).removeprefix(f"/drives/{DRIVE_ID}")
            if route == "/root/children" or (route.startswith("/root:/") and route.endswith(":/children")):
                self.requests.append(request)
                folder = "" if route == "/root/children" else route[len("/root:/") : -len(":/children")]
                value = []
                for item_id, item in self.items.items():
                    parent, _, _name = item["path"].rpartition("/")
                    if parent == folder:
                        value.append(self._entry(item_id))
                for known in sorted(self.folders):
                    parent, _, name = known.rpartition("/")
                    if parent == folder:
                        value.append(
                            {"id": f"01FOLDER{name}", "name": name, "webUrl": f"{DRIVE_URL}/{known}", "folder": {}}
                        )
                return httpx.Response(200, json={"value": value})
            if route.startswith("/root:/") and route[len("/root:/") :] in self.folders:
                self.requests.append(request)
                name = route.rsplit("/", 1)[-1]
                return httpx.Response(
                    200,
                    json={"id": f"01FOLDER{name}", "name": name, "webUrl": f"{DRIVE_URL}/{name}", "folder": {}},
                )
        return super().__call__(request)

    def item_requests(self):
        return [r for r in self.requests if r.url.host == "graph.microsoft.com"]


@pytest.fixture
def graph():
    return Graph()


@pytest.fixture
def sharepoint(graph):
    """SharePoint switched on, with the real client talking to the fake Graph."""
    cache.clear()
    settings = SharePointSettings(enabled=True, tenant_id=TENANT, client_id=CLIENT_ID, client_secret="s3cr3t")

    def client(*args, **kwargs):
        kwargs.pop("transport", None)
        return SharePointClient(*args, transport=httpx.MockTransport(graph), sleep=lambda s: None, **kwargs)

    with (
        mock.patch.object(sharepoint_config, "get_sharepoint_settings", return_value=settings),
        mock.patch.object(sharepoint_config, "SharePointClient", side_effect=client),
    ):
        yield settings
    cache.clear()


@pytest.fixture
def sharepoint_off():
    settings = SharePointSettings(enabled=False, tenant_id="", client_id="", client_secret="")
    with mock.patch.object(sharepoint_config, "get_sharepoint_settings", return_value=settings):
        yield settings


@pytest.fixture(autouse=True)
def jobs(db):
    """The background jobs, stood in for: the checksum check and the activity of attaching and removing."""
    with (
        mock.patch("plane.db.mixins.soft_delete_related_objects.delay"),
        mock.patch("plane.bgtasks.document_checksum_task.verify_document_version_checksum.delay") as checksum,
        mock.patch("plane.app.views.issue.document_attachment.issue_activity") as created,
        mock.patch("plane.app.views.issue.attachment.issue_activity") as removed,
    ):
        yield SimpleNamespace(checksum=checksum, created=created, removed=removed)


@pytest.fixture
def project(workspace, create_user):
    project = Project.objects.create(name="Packaging", identifier="PACK", workspace=workspace, created_by=create_user)
    ProjectMember.objects.create(project=project, member=create_user, role=ADMIN, is_active=True)
    State.objects.create(
        name="Todo", group="unstarted", color="#fff", project=project, workspace=workspace, default=True
    )
    return project


@pytest.fixture
def library(workspace):
    return DocumentLibrary.objects.create(
        workspace=workspace,
        name="Documents",
        site_id=SITE_ID,
        drive_id=DRIVE_ID,
        root_path="Pi-Plane",
        web_url=DRIVE_URL,
        is_default=True,
    )


def _issue(project, name="Label", created_by=None):
    issue = Issue.objects.create(
        name=name, project=project, workspace=project.workspace, state=State.objects.get(project=project)
    )
    if created_by is not None:
        Issue.objects.filter(pk=issue.pk).update(created_by=created_by)
        issue.refresh_from_db()
    return issue


@pytest.fixture
def issue(project):
    return _issue(project)


def _person(workspace, project, email, role):
    user = User.objects.create(email=email, username=email)
    WorkspaceMember.objects.create(workspace=workspace, member=user, role=role)
    ProjectMember.objects.create(project=project, member=user, role=role, workspace=workspace, is_active=True)
    return user


def _client(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def _urls(project, issue):
    slug = project.workspace.slug
    root = f"/api/workspaces/{slug}/projects/{project.id}"
    return {
        "target": f"{root}/issues/{issue.id}/document-attachments/target/",
        "attach": f"{root}/issues/{issue.id}/document-attachments/",
        "browse": f"{root}/issues/{issue.id}/document-attachments/browse/",
        "link": f"{root}/issues/{issue.id}/document-attachments/link/",
        "begin": f"{root}/documents/uploads/",
        "list": f"/api/assets/v2/workspaces/{slug}/projects/{project.id}/issues/{issue.id}/attachments/",
        "list_v1": f"{root}/issues/{issue.id}/issue-attachments/",
    }


def _folder(issue):
    return f"Pi-Plane/PACK/PACK-{issue.sequence_id}"


def _upload_and_attach(client, project, issue, graph, name="Label front.pdf", content=PDF):
    urls = _urls(project, issue)
    begun = client.post(
        urls["begin"],
        {
            "name": name,
            "type": "application/pdf",
            "size": len(content),
            "issue_id": str(issue.id),
            "provider": "sharepoint",
        },
        format="json",
    )
    assert begun.status_code == 200, begun.data
    assert begun.data["upload"]["kind"] == "upload_session"
    graph.upload(begun.data["upload"]["url"], content)
    import hashlib

    return begun, client.post(
        urls["attach"],
        {"upload_token": begun.data["upload_token"], "sha256": hashlib.sha256(content).hexdigest()},
        format="json",
    )


def _native_attachment(project, issue, user, name="old.pdf"):
    return FileAsset.objects.create(
        workspace_id=project.workspace_id,
        project_id=project.id,
        issue_id=issue.id,
        created_by=user,
        entity_type=FileAsset.EntityTypeContext.ISSUE_ATTACHMENT,
        asset=f"{project.workspace_id}/abc-{name}",
        is_uploaded=True,
        size=10,
        attributes={"name": name, "type": "application/pdf", "size": 10},
    )


@pytest.mark.contract
class TestAvailability:
    def test_available_with_a_default_library(self, session_client, project, issue, library, sharepoint):
        response = session_client.get(_urls(project, issue)["target"])
        assert response.status_code == 200, response.data
        assert response.data["available"] is True
        assert response.data["reason"] == ""
        assert response.data["library"]["name"] == "Documents"
        assert response.data["library"]["has_address"] is True
        assert response.data["max_file_size"] > 0

    def test_not_available_when_sharepoint_is_off_and_it_says_why(
        self, session_client, project, issue, library, sharepoint_off
    ):
        response = session_client.get(_urls(project, issue)["target"])
        assert response.status_code == 200
        assert response.data["available"] is False
        assert response.data["reason"] == "sharepoint_off"
        assert response.data["library"] is None
        assert "SharePoint" in response.data["message"]

    def test_not_available_without_a_library(self, session_client, project, issue, sharepoint):
        response = session_client.get(_urls(project, issue)["target"])
        assert (response.data["available"], response.data["reason"]) == (False, "no_library")

    def test_not_available_when_the_project_keeps_files_in_pi_plane(
        self, session_client, project, issue, library, sharepoint
    ):
        ProjectDocumentSettings.objects.create(project=project, store="native")
        response = session_client.get(_urls(project, issue)["target"])
        assert (response.data["available"], response.data["reason"]) == (False, "chosen")

    def test_a_library_chosen_by_the_project_wins(self, session_client, workspace, project, issue, library, sharepoint):
        other = DocumentLibrary.objects.create(
            workspace=workspace, name="Artwork", site_id=SITE_ID, drive_id=DRIVE_ID, root_path="Art", web_url=DRIVE_URL
        )
        ProjectDocumentSettings.objects.create(project=project, store="sharepoint", library=other)
        assert session_client.get(_urls(project, issue)["target"]).data["library"]["id"] == str(other.id)

    def test_guests_and_strangers_do_not_get_the_actions(self, workspace, project, issue, library, sharepoint):
        guest = _person(workspace, project, "guest@example.com", GUEST)
        stranger = User.objects.create(email="stranger@example.com", username="stranger@example.com")
        urls = _urls(project, issue)
        for client in (_client(guest), _client(stranger)):
            assert client.get(urls["target"]).status_code == 403
            assert client.get(urls["browse"]).status_code == 403
            assert client.post(urls["link"], {"path": "a.pdf"}, format="json").status_code == 403
            assert client.post(urls["attach"], {}, format="json").status_code == 403

    def test_a_work_item_of_another_project_is_not_found(self, session_client, workspace, project, library, sharepoint):
        other = Project.objects.create(name="Other", identifier="OTH", workspace=workspace)
        ProjectMember.objects.create(project=other, member=project.created_by, role=ADMIN, is_active=True)
        State.objects.create(
            name="Todo", group="unstarted", color="#fff", project=other, workspace=workspace, default=True
        )
        foreign = _issue(other)
        urls = _urls(project, foreign)
        assert session_client.get(urls["target"]).status_code == 404
        assert session_client.get(urls["browse"]).status_code == 404
        assert session_client.post(urls["link"], {"path": "a.pdf"}, format="json").status_code == 404


@pytest.mark.contract
class TestUploadToSharePoint:
    def test_the_file_goes_to_the_work_items_folder_and_is_attached(
        self,
        session_client,
        create_user,
        project,
        issue,
        library,
        sharepoint,
        graph,
        jobs,
        django_capture_on_commit_callbacks,
    ):
        with django_capture_on_commit_callbacks(execute=True):
            begun, response = _upload_and_attach(session_client, project, issue, graph, "Label front.pdf")
        assert response.status_code == 201, response.data
        assert begun.data["provider"] == "sharepoint"
        data = response.data
        assert data["source"] == "sharepoint"
        assert data["attributes"] == {"name": "Label front.pdf", "type": "application/pdf", "size": len(PDF)}
        assert data["document_version"] == 1
        assert data["checksum_status"] == "pending"
        assert data["web_url"] == f"{DRIVE_URL}/{_folder(issue)}/Label front.pdf"
        assert str(data["document_id"]) == str(Document.objects.get().id)

        document = Document.objects.get()
        assert (document.issue_id, document.provider, document.library_id) == (issue.id, "sharepoint", library.id)
        assert graph.items[document.external_item_id]["path"] == f"{_folder(issue)}/Label front.pdf"
        asset = FileAsset.objects.get(pk=data["id"])
        assert (asset.entity_type, asset.external_source, asset.external_id) == (
            "ISSUE_ATTACHMENT",
            DOCUMENT_ATTACHMENT_SOURCE,
            str(document.id),
        )
        assert asset.is_uploaded and asset.created_by_id == create_user.id
        jobs.checksum.assert_called_once()
        assert jobs.created.delay.call_args.kwargs["type"] == "attachment.activity.created"
        jobs.checksum.assert_called_once_with(str(DocumentVersion.objects.get().id))

    def test_finishing_twice_answers_the_same_attachment_and_logs_once(
        self, session_client, project, issue, library, sharepoint, graph, jobs
    ):
        urls = _urls(project, issue)
        begun, first = _upload_and_attach(session_client, project, issue, graph)
        second = session_client.post(
            urls["attach"], {"upload_token": begun.data["upload_token"], "sha256": "0" * 64}, format="json"
        )
        assert second.status_code == 200, second.data
        assert second.data["id"] == first.data["id"]
        assert FileAsset.objects.filter(external_source=DOCUMENT_ATTACHMENT_SOURCE).count() == 1
        assert jobs.created.delay.call_count == 1

    def test_no_silent_fallback_to_pi_plane_storage(self, session_client, project, issue, library, sharepoint_off):
        urls = _urls(project, issue)
        response = session_client.post(
            urls["begin"],
            {
                "name": "a.pdf",
                "type": "application/pdf",
                "size": 10,
                "issue_id": str(issue.id),
                "provider": "sharepoint",
            },
            format="json",
        )
        assert response.status_code == 409
        assert response.data["error_code"] == "sharepoint_unavailable"

    def test_an_upload_of_another_work_item_is_not_an_attachment_here(
        self, session_client, project, issue, library, sharepoint, graph
    ):
        elsewhere = _issue(project, "Other")
        begun, _ = _upload_and_attach(session_client, project, elsewhere, graph, "x.pdf")
        # that attached it to `elsewhere`; the same token must not attach to `issue`
        response = session_client.post(
            _urls(project, issue)["attach"],
            {"upload_token": begun.data["upload_token"], "sha256": "0" * 64},
            format="json",
        )
        assert response.status_code == 400
        assert response.data["error_code"] == "invalid_upload_token"
        assert not FileAsset.objects.filter(issue=issue).exists()

    def test_a_name_that_is_taken_in_sharepoint_is_refused_with_its_code(
        self, session_client, project, issue, library, sharepoint, graph
    ):
        graph.add_file(f"{_folder(issue)}/Label front.pdf")
        response = session_client.post(
            _urls(project, issue)["begin"],
            {
                "name": "Label front.pdf",
                "type": "application/pdf",
                "size": 10,
                "issue_id": str(issue.id),
                "provider": "sharepoint",
            },
            format="json",
        )
        assert response.status_code == 409
        assert response.data["error_code"] == "name_taken"


@pytest.mark.contract
class TestBrowse:
    def test_lists_the_root_folder_of_the_library_folders_first(
        self, session_client, project, issue, library, sharepoint, graph
    ):
        graph.folders.update({"Pi-Plane/PACK", "Pi-Plane/Archive"})
        graph.add_file("Pi-Plane/readme.pdf")
        graph.add_file("Pi-Plane/tool.exe")
        graph.add_file("Elsewhere/secret.pdf")
        response = session_client.get(_urls(project, issue)["browse"])
        assert response.status_code == 200, response.data
        assert response.data["path"] == ""
        names = [(entry["name"], entry["is_folder"]) for entry in response.data["entries"]]
        assert names == [("Archive", True), ("PACK", True), ("readme.pdf", False), ("tool.exe", False)]
        by_name = {entry["name"]: entry for entry in response.data["entries"]}
        assert by_name["readme.pdf"]["linkable"] is True
        assert by_name["tool.exe"]["linkable"] is False
        assert by_name["PACK"]["path"] == "PACK"

    def test_opens_a_subfolder_inside_the_root_folder(self, session_client, project, issue, library, sharepoint, graph):
        graph.folders.add("Pi-Plane/PACK")
        graph.add_file("Pi-Plane/PACK/a.pdf")
        response = session_client.get(_urls(project, issue)["browse"], {"path": "PACK"})
        assert response.status_code == 200, response.data
        assert [entry["path"] for entry in response.data["entries"]] == ["PACK/a.pdf"]

    @pytest.mark.parametrize("path", ["..", "../Elsewhere", "PACK/../../x", "a:b", "%2e%2e"])
    def test_never_leaves_the_root_folder_and_never_asks_graph(
        self, session_client, project, issue, library, sharepoint, graph, path
    ):
        response = session_client.get(_urls(project, issue)["browse"], {"path": path})
        assert response.status_code == 400
        assert response.data["error_code"] == "invalid_path"
        assert graph.item_requests() == []

    def test_says_why_when_there_is_no_library(self, session_client, project, issue, sharepoint, graph):
        response = session_client.get(_urls(project, issue)["browse"])
        assert response.status_code == 409
        assert response.data["error_code"] == "sharepoint_unavailable"
        assert graph.item_requests() == []

    def test_says_why_when_sharepoint_is_off(self, session_client, project, issue, library, sharepoint_off):
        response = session_client.get(_urls(project, issue)["browse"])
        assert response.status_code == 409
        assert response.data["error_code"] == "sharepoint_unavailable"


@pytest.mark.contract
class TestLinkExistingFile:
    def test_links_by_path_without_copying(
        self,
        session_client,
        create_user,
        project,
        issue,
        library,
        sharepoint,
        graph,
        jobs,
        django_capture_on_commit_callbacks,
    ):
        item_id = graph.add_file("Pi-Plane/PACK/Label.pdf")
        with django_capture_on_commit_callbacks(execute=True):
            response = session_client.post(_urls(project, issue)["link"], {"path": "PACK/Label.pdf"}, format="json")
        assert response.status_code == 201, response.data
        assert response.data["source"] == "sharepoint"
        assert response.data["attributes"]["name"] == "Label.pdf"
        assert response.data["attributes"]["size"] == len(PDF)
        document = Document.objects.get()
        assert (document.external_item_id, document.external_drive_id, document.issue_id) == (
            item_id,
            DRIVE_ID,
            issue.id,
        )
        assert document.mime_type == "application/pdf"
        version = DocumentVersion.objects.get()
        # recorded as the file is, with the checksum left to the background check, as adopting does
        assert (version.number, version.source, version.checksum_status, version.sha256) == (
            1,
            "adopted",
            "pending",
            "",
        )
        assert version.external_version_id == "1.0"
        jobs.checksum.assert_called_once_with(str(version.id))
        # nothing was written to SharePoint
        assert not any(r.method == "POST" and "createUploadSession" in r.url.path for r in graph.item_requests())
        assert len(graph.items) == 1
        assert jobs.created.delay.call_args.kwargs["type"] == "attachment.activity.created"

    def test_links_by_pasted_address(self, session_client, project, issue, library, sharepoint, graph):
        graph.add_file("Pi-Plane/PACK/Label front.pdf")
        url = f"{DRIVE_URL}/Pi-Plane/PACK/Label%20front.pdf?web=1"
        response = session_client.post(_urls(project, issue)["link"], {"url": url}, format="json")
        assert response.status_code == 201, response.data
        assert response.data["attributes"]["name"] == "Label front.pdf"

    @pytest.mark.parametrize(
        "url, code",
        [
            ("https://example.com/sites/Projects/Shared%20Documents/Pi-Plane/a.pdf", "outside_library"),
            ("https://evil.sharepoint.com/sites/Projects/Shared%20Documents/Pi-Plane/a.pdf", "outside_library"),
            (f"{DRIVE_URL}/Other/a.pdf", "outside_library"),
            (f"{DRIVE_URL}/Pi-Plane/../Other/a.pdf", "invalid_path"),
            ("http://contoso.sharepoint.com/sites/Projects/Shared%20Documents/Pi-Plane/a.pdf", "invalid_url"),
            ("javascript:alert(1)", "invalid_url"),
            (f"{DRIVE_URL}/Pi-Plane", "not_a_file"),
            ("https://contoso.sharepoint.com/:b:/s/Projects/Shared%20Documents/Pi-Plane/a.pdf", "sharing_link"),
        ],
    )
    def test_an_address_outside_the_library_is_refused_before_any_request(
        self, session_client, project, issue, library, sharepoint, graph, url, code
    ):
        response = session_client.post(_urls(project, issue)["link"], {"url": url}, format="json")
        assert response.status_code == 400, response.data
        assert response.data["error_code"] == code
        assert graph.item_requests() == []
        assert not Document.objects.exists()

    @pytest.mark.parametrize("path", ["..", "../Elsewhere/a.pdf", "PACK/../../a.pdf", "a:b.pdf"])
    def test_a_path_that_leaves_the_root_folder_is_refused_before_any_request(
        self, session_client, project, issue, library, sharepoint, graph, path
    ):
        graph.add_file("Elsewhere/a.pdf")
        response = session_client.post(_urls(project, issue)["link"], {"path": path}, format="json")
        assert response.status_code == 400
        assert response.data["error_code"] == "invalid_path"
        assert graph.item_requests() == []

    def test_a_missing_file_a_folder_and_nothing_are_refused(
        self, session_client, project, issue, library, sharepoint, graph
    ):
        graph.folders.add("Pi-Plane/PACK")
        link = _urls(project, issue)["link"]
        missing = session_client.post(link, {"path": "PACK/none.pdf"}, format="json")
        assert (missing.status_code, missing.data["error_code"]) == (404, "file_missing")
        folder = session_client.post(link, {"path": "PACK"}, format="json")
        assert (folder.status_code, folder.data["error_code"]) == (400, "not_a_file")
        nothing = session_client.post(link, {}, format="json")
        assert (nothing.status_code, nothing.data["error_code"]) == (400, "invalid_path")
        assert not Document.objects.exists()

    def test_a_type_attachments_do_not_take_is_refused(
        self, session_client, project, issue, library, sharepoint, graph
    ):
        graph.add_file("Pi-Plane/run.exe")
        response = session_client.post(_urls(project, issue)["link"], {"path": "run.exe"}, format="json")
        assert (response.status_code, response.data["error_code"]) == (400, "invalid_type")

    def test_a_file_over_the_sharepoint_limit_is_refused(
        self, session_client, project, issue, library, sharepoint, graph
    ):
        graph.add_file("Pi-Plane/big.pdf")
        with mock.patch("plane.utils.document_store.sharepoint.SharePointStore.max_file_size", return_value=3):
            response = session_client.post(_urls(project, issue)["link"], {"path": "big.pdf"}, format="json")
        assert (response.status_code, response.data["error_code"]) == (400, "file_too_large")

    def test_the_same_file_twice_is_refused_and_logged_once(
        self, session_client, project, issue, library, sharepoint, graph, jobs
    ):
        graph.add_file("Pi-Plane/a.pdf")
        link = _urls(project, issue)["link"]
        assert session_client.post(link, {"path": "a.pdf"}, format="json").status_code == 201
        again = session_client.post(link, {"path": "a.pdf"}, format="json")
        assert (again.status_code, again.data["error_code"]) == (409, "already_attached")
        assert Document.objects.count() == 1 and DocumentVersion.objects.count() == 1
        assert jobs.created.delay.call_count == 1

    def test_the_same_file_on_two_work_items_makes_two_documents(
        self, session_client, project, issue, library, sharepoint, graph
    ):
        graph.add_file("Pi-Plane/a.pdf")
        second = _issue(project, "Second")
        assert session_client.post(_urls(project, issue)["link"], {"path": "a.pdf"}, format="json").status_code == 201
        assert session_client.post(_urls(project, second)["link"], {"path": "a.pdf"}, format="json").status_code == 201
        assert Document.objects.count() == 2

    def test_without_a_library_or_with_sharepoint_off_it_says_why(
        self, session_client, project, issue, sharepoint, graph
    ):
        response = session_client.post(_urls(project, issue)["link"], {"path": "a.pdf"}, format="json")
        assert (response.status_code, response.data["error_code"]) == (409, "sharepoint_unavailable")
        assert graph.item_requests() == []

    def test_a_member_may_link_as_well(self, workspace, project, issue, library, sharepoint, graph):
        graph.add_file("Pi-Plane/a.pdf")
        member = _person(workspace, project, "member@example.com", MEMBER)
        response = _client(member).post(_urls(project, issue)["link"], {"path": "a.pdf"}, format="json")
        assert response.status_code == 201, response.data


@pytest.mark.contract
class TestMixedList:
    def test_both_kinds_come_in_one_list_with_a_source(
        self, session_client, create_user, project, issue, library, sharepoint, graph
    ):
        native = _native_attachment(project, issue, create_user)
        graph.add_file("Pi-Plane/a.pdf")
        linked = session_client.post(_urls(project, issue)["link"], {"path": "a.pdf"}, format="json").data
        urls = _urls(project, issue)
        for key in ("list", "list_v1"):
            response = session_client.get(urls[key])
            assert response.status_code == 200, response.data
            by_id = {str(entry["id"]): entry for entry in response.data}
            assert set(by_id) == {str(native.id), str(linked["id"])}
            assert by_id[str(native.id)]["source"] == "native"
            assert by_id[str(native.id)]["document_id"] is None
            assert by_id[str(native.id)]["web_url"] == ""
            assert by_id[str(linked["id"])]["source"] == "sharepoint"
            assert by_id[str(linked["id"])]["document_version"] == 1
            assert by_id[str(linked["id"])]["web_url"].endswith("/Pi-Plane/a.pdf")
            assert by_id[str(linked["id"])]["attributes"]["name"] == "a.pdf"

    def test_the_list_shows_the_latest_size_after_a_new_version(
        self, session_client, project, issue, library, sharepoint, graph
    ):
        graph.add_file("Pi-Plane/a.pdf")
        linked = session_client.post(_urls(project, issue)["link"], {"path": "a.pdf"}, format="json").data
        document = Document.objects.get()
        DocumentVersion.objects.create(
            document=document,
            project=project,
            workspace=project.workspace,
            number=2,
            mime_type="application/pdf",
            size=999,
            uploaded_at=document.created_at,
        )
        entry = session_client.get(_urls(project, issue)["list"]).data[0]
        assert (entry["document_version"], entry["attributes"]["size"], str(entry["id"])) == (2, 999, str(linked["id"]))

    def test_the_work_items_attachment_count_counts_both(
        self, session_client, create_user, project, issue, library, sharepoint, graph
    ):
        _native_attachment(project, issue, create_user)
        graph.add_file("Pi-Plane/a.pdf")
        session_client.post(_urls(project, issue)["link"], {"path": "a.pdf"}, format="json")
        # the same expression the work item list and detail views annotate with
        count = FileAsset.objects.filter(
            issue_id=issue.id, entity_type=FileAsset.EntityTypeContext.ISSUE_ATTACHMENT
        ).count()
        assert count == 2

    def test_guests_read_the_mixed_list_where_they_may_read_attachments(
        self, workspace, create_user, project, library, sharepoint, graph
    ):
        guest = _person(workspace, project, "guest@example.com", GUEST)
        own = _issue(project, "Own", created_by=guest)
        graph.add_file("Pi-Plane/a.pdf")
        # attached by an admin to the guest's own work item
        admin_client = _client(create_user)
        assert admin_client.post(_urls(project, own)["link"], {"path": "a.pdf"}, format="json").status_code == 201
        listed = _client(guest).get(_urls(project, own)["list"])
        assert listed.status_code == 200 and [entry["source"] for entry in listed.data] == ["sharepoint"]
        # a restricted guest sees nothing of work items they did not create
        other = _issue(project, "Other")
        assert _client(guest).get(_urls(project, other)["list"]).status_code == 403


@pytest.mark.contract
class TestDownloadAndRemoval:
    def _linked(self, client, project, issue, graph, path="a.pdf"):
        graph.add_file(f"Pi-Plane/{path}")
        return client.post(_urls(project, issue)["link"], {"path": path}, format="json").data

    def test_the_attachment_address_redirects_through_the_store(
        self, session_client, project, issue, library, sharepoint, graph
    ):
        linked = self._linked(session_client, project, issue, graph)
        response = session_client.get(f"{_urls(project, issue)['list']}{linked['id']}/")
        assert response.status_code == 302
        assert response["Location"].startswith(f"{SP}/download/")

    def test_a_version_whose_checksum_does_not_match_is_not_served_silently(
        self, session_client, project, issue, library, sharepoint, graph
    ):
        linked = self._linked(session_client, project, issue, graph)
        DocumentVersion.objects.update(checksum_status="mismatch")
        url = f"{_urls(project, issue)['list']}{linked['id']}/"
        response = session_client.get(url)
        assert (response.status_code, response.data["error_code"]) == (409, "checksum_mismatch")
        assert session_client.get(url, {"accept_mismatch": "true"}).status_code == 302

    def test_a_file_deleted_in_sharepoint_answers_file_missing(
        self, session_client, project, issue, library, sharepoint, graph
    ):
        linked = self._linked(session_client, project, issue, graph)
        graph.items.clear()
        response = session_client.get(f"{_urls(project, issue)['list']}{linked['id']}/")
        assert (response.status_code, response.data["error_code"]) == (404, "file_missing")
        # the attachment is still listed, so a person can remove it
        assert len(session_client.get(_urls(project, issue)["list"]).data) == 1

    def test_the_download_still_works_after_sharepoint_is_switched_off_it_says_not_configured(
        self, session_client, project, issue, library, sharepoint, graph
    ):
        linked = self._linked(session_client, project, issue, graph)
        off = SharePointSettings(enabled=False, tenant_id="", client_id="", client_secret="")
        with mock.patch.object(sharepoint_config, "get_sharepoint_settings", return_value=off):
            response = session_client.get(f"{_urls(project, issue)['list']}{linked['id']}/")
        assert (response.status_code, response.data["error_code"]) == (409, "not_configured")

    @pytest.mark.parametrize("endpoint", ["v2", "v1"])
    def test_removing_drops_the_link_only_and_never_touches_sharepoint(
        self, session_client, project, issue, library, sharepoint, graph, jobs, endpoint
    ):
        linked = self._linked(session_client, project, issue, graph)
        urls = _urls(project, issue)
        url = f"{urls['list'] if endpoint == 'v2' else urls['list_v1']}{linked['id']}/"
        before = len(graph.requests)
        response = session_client.delete(url)
        assert response.status_code == 204
        assert len(graph.requests) == before, "removing an attachment must not call Microsoft Graph"
        assert not FileAsset.objects.filter(pk=linked["id"]).exists()
        assert session_client.get(urls["list"]).data == []
        # the document record and the file stay
        assert Document.objects.count() == 1
        assert len(graph.items) == 1
        assert jobs.removed.delay.call_args.kwargs["type"] == "attachment.activity.deleted"

    def test_the_file_can_be_linked_again_after_removal_reusing_its_document(
        self, session_client, project, issue, library, sharepoint, graph
    ):
        linked = self._linked(session_client, project, issue, graph)
        session_client.delete(f"{_urls(project, issue)['list']}{linked['id']}/")
        again = session_client.post(_urls(project, issue)["link"], {"path": "a.pdf"}, format="json")
        assert again.status_code == 201, again.data
        assert Document.objects.count() == 1 and DocumentVersion.objects.count() == 1

    def test_confirming_an_upload_of_a_sharepoint_attachment_does_nothing_in_pi_plane_storage(
        self, session_client, project, issue, library, sharepoint, graph
    ):
        linked = self._linked(session_client, project, issue, graph)
        with mock.patch("plane.app.views.issue.attachment.get_asset_object_metadata") as metadata:
            response = session_client.patch(f"{_urls(project, issue)['list']}{linked['id']}/")
        assert response.status_code == 204
        metadata.delay.assert_not_called()
