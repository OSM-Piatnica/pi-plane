# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""
The pure parts of SharePoint files as attachments (B5): paths inside the library, pasted addresses, the listing of a
folder, and the attachment rows' bookkeeping that needs no database.
"""

from types import SimpleNamespace

import httpx
import pytest

from plane.db.models.document import DOCUMENT_ATTACHMENT_SOURCE
from plane.utils.document_store.attachments import (
    AttachmentLinkError,
    browse_entries,
    clean_relative_path,
    is_document_attachment,
    mime_type_for,
    relative_path_from_url,
)
from plane.utils.sharepoint.client import DriveItem, SharePointClient

pytestmark = pytest.mark.unit

DRIVE_URL = "https://contoso.sharepoint.com/sites/Projects/Shared%20Documents"
LIBRARY = SimpleNamespace(web_url=DRIVE_URL, root_path="Pi-Plane", drive_id="b!drive")
ROOT_LIBRARY = SimpleNamespace(web_url=DRIVE_URL, root_path="", drive_id="b!drive")
BASE = "https://contoso.sharepoint.com/sites/Projects/Shared%20Documents/Pi-Plane"


class TestCleanRelativePath:
    @pytest.mark.parametrize(
        "value, expected",
        [
            (None, ()),
            ("", ()),
            ("/", ()),
            ("PACK/PACK-1/label.pdf", ("PACK", "PACK-1", "label.pdf")),
            ("/PACK//PACK-1/", ("PACK", "PACK-1")),
            ("PACK\\label.pdf", ("PACK", "label.pdf")),
            (" a / b ", ("a", "b")),
        ],
    )
    def test_accepts_and_tidies(self, value, expected):
        assert clean_relative_path(value) == expected

    @pytest.mark.parametrize(
        "value", ["..", "a/../b", "../outside", "a/./b", "a:b", "a?b", "50%", "#x", "x.", "a/b/" + "c/" * 31 + "d"]
    )
    def test_refuses_what_could_leave_the_root_or_break_an_address(self, value):
        with pytest.raises(AttachmentLinkError) as error:
            clean_relative_path(value)
        assert error.value.code == "invalid_path"


class TestRelativePathFromUrl:
    def test_a_direct_address(self):
        assert relative_path_from_url(LIBRARY, f"{BASE}/PACK/PACK-1/Label%20front.pdf") == (
            "PACK",
            "PACK-1",
            "Label front.pdf",
        )

    def test_the_host_and_the_folder_names_are_compared_without_case(self):
        url = "https://CONTOSO.sharepoint.com/sites/projects/shared%20documents/pi-plane/PACK/a.pdf"
        assert relative_path_from_url(LIBRARY, url) == ("PACK", "a.pdf")

    def test_a_library_without_a_root_folder(self):
        assert relative_path_from_url(ROOT_LIBRARY, f"{DRIVE_URL}/a/b.pdf") == ("a", "b.pdf")

    def test_the_all_items_form(self):
        url = (
            "https://contoso.sharepoint.com/sites/Projects/Shared%20Documents/Forms/AllItems.aspx"
            "?id=%2Fsites%2FProjects%2FShared%20Documents%2FPi-Plane%2FPACK%2Fa.pdf&parent=%2Fx"
        )
        assert relative_path_from_url(LIBRARY, url) == ("PACK", "a.pdf")

    @pytest.mark.parametrize(
        "url, code",
        [
            ("", "invalid_url"),
            ("not a url", "invalid_url"),
            ("http://contoso.sharepoint.com/sites/Projects/Shared%20Documents/Pi-Plane/a.pdf", "invalid_url"),
            ("https://user:pw@contoso.sharepoint.com/sites/Projects/Shared%20Documents/Pi-Plane/a.pdf", "invalid_url"),
            (f"{BASE}/a\\b.pdf", "invalid_url"),
            (f"{BASE}/a\x00.pdf", "invalid_url"),
            # another host, also another SharePoint tenant, and a host that only starts with the library's
            ("https://example.com/sites/Projects/Shared%20Documents/Pi-Plane/a.pdf", "outside_library"),
            ("https://other.sharepoint.com/sites/Projects/Shared%20Documents/Pi-Plane/a.pdf", "outside_library"),
            (
                "https://contoso.sharepoint.com.evil.test/sites/Projects/Shared%20Documents/Pi-Plane/a.pdf",
                "outside_library",
            ),
            ("https://contoso.sharepoint.com:8443/sites/Projects/Shared%20Documents/Pi-Plane/a.pdf", "outside_library"),
            # another library of the site, a sibling folder, the library itself, a parent
            ("https://contoso.sharepoint.com/sites/Projects/Artwork/Pi-Plane/a.pdf", "outside_library"),
            ("https://contoso.sharepoint.com/sites/Projects/Shared%20Documents/Other/a.pdf", "outside_library"),
            ("https://contoso.sharepoint.com/sites/Projects/Shared%20Documents/a.pdf", "outside_library"),
            # a way out through the root folder
            (f"{BASE}/../Other/a.pdf", "invalid_path"),
            (f"{BASE}/%2e%2e/Other/a.pdf", "invalid_path"),
            (f"{BASE}/PACK%2F..%2F..%2Fa.pdf", "invalid_path"),
            # the root folder itself, and a sharing link
            (BASE, "not_a_file"),
            (f"{BASE}/", "not_a_file"),
            ("https://contoso.sharepoint.com/:b:/s/Projects/EaBcDeF", "sharing_link"),
            ("https://contoso.sharepoint.com/:b:/s/Projects/Shared%20Documents/Pi-Plane/a.pdf", "sharing_link"),
        ],
    )
    def test_refuses_what_is_not_a_file_of_the_library(self, url, code):
        with pytest.raises(AttachmentLinkError) as error:
            relative_path_from_url(LIBRARY, url)
        assert error.value.code == code

    def test_a_library_without_an_address_cannot_be_matched(self):
        with pytest.raises(AttachmentLinkError) as error:
            relative_path_from_url(SimpleNamespace(web_url="", root_path=""), f"{BASE}/a.pdf")
        assert error.value.code == "url_unavailable"


class TestMimeType:
    @pytest.mark.parametrize(
        "name, expected",
        [
            ("Label.PDF", "application/pdf"),
            ("a.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
            ("photo.jpg", "image/jpeg"),
            ("photo.png", "image/png"),
            ("notes.md", "text/markdown"),
            ("noextension", ""),
            ("run.exe", ""),
        ],
    )
    def test_only_types_attachments_accept(self, name, expected):
        assert mime_type_for(name) == expected


def _item(name, folder=False, size=10):
    return DriveItem(id=f"01{name}", name=name, web_url=f"https://x/{name}", etag="1", is_folder=folder, size=size)


class FakeStore:
    def __init__(self, library, items):
        self.library = library
        self.items = items
        self.listed = []

    def list_folder(self, path=""):
        self.listed.append(path)
        return self.items


class TestBrowseEntries:
    def test_folders_first_then_by_name_with_what_can_be_linked(self):
        store = FakeStore(
            LIBRARY,
            [
                _item("b.pdf"),
                _item("Zeta", folder=True),
                _item("a.pdf"),
                _item("alpha", folder=True),
                _item("tool.exe"),
                _item("empty.pdf", size=0),
                _item("odd#name.pdf"),
                _item("odd#folder", folder=True),
            ],
        )
        entries = browse_entries(store, ("PACK",))
        assert store.listed == ["PACK"]
        assert [(entry["name"], entry["is_folder"]) for entry in entries] == [
            ("alpha", True),
            ("Zeta", True),
            ("a.pdf", False),
            ("b.pdf", False),
            ("empty.pdf", False),
            ("odd#name.pdf", False),
            ("tool.exe", False),
        ]
        by_name = {entry["name"]: entry for entry in entries}
        assert by_name["alpha"]["path"] == "PACK/alpha"
        assert by_name["a.pdf"]["path"] == "PACK/a.pdf"
        assert by_name["a.pdf"]["linkable"] is True
        assert by_name["a.pdf"]["mime_type"] == "application/pdf"
        assert by_name["tool.exe"]["linkable"] is False
        assert by_name["empty.pdf"]["linkable"] is False
        assert by_name["odd#name.pdf"]["linkable"] is False

    def test_the_library_system_folder_is_hidden_at_the_root_of_a_library_only(self):
        items = [_item("Forms", folder=True), _item("PACK", folder=True)]
        assert [e["name"] for e in browse_entries(FakeStore(ROOT_LIBRARY, items), ())] == ["PACK"]
        assert [e["name"] for e in browse_entries(FakeStore(LIBRARY, items), ())] == ["Forms", "PACK"]
        assert [e["name"] for e in browse_entries(FakeStore(ROOT_LIBRARY, items), ("PACK",))] == ["Forms", "PACK"]


class TestListFolderOnTheClient:
    """The Graph address the new client call asks for (a fake transport; unverified against a real tenant, B1)."""

    def _client(self, handler):
        return SharePointClient(
            "72f988bf-86f1-41af-91ab-2d7cd011db47",
            "6731de76-14a6-49ae-97bc-6eba6914391e",
            "secret",
            transport=httpx.MockTransport(handler),
            sleep=lambda seconds: None,
        )

    def test_asks_for_the_children_of_the_folder_by_path_and_follows_next_links(self):
        seen = []

        def handler(request):
            if request.url.host == "login.microsoftonline.com":
                return httpx.Response(200, json={"access_token": "t", "expires_in": 3600})
            seen.append(str(request.url.path))
            if len(seen) == 1:
                return httpx.Response(
                    200,
                    json={
                        "value": [{"id": "1", "name": "a.pdf", "size": 3}],
                        "@odata.nextLink": "https://graph.microsoft.com/v1.0/next-page",
                    },
                )
            return httpx.Response(200, json={"value": [{"id": "2", "name": "Sub", "folder": {}}]})

        with self._client(handler) as client:
            items = client.list_folder("b!drive", "Pi-Plane/PACK 1")
        assert seen[0] == "/v1.0/drives/b!drive/root:/Pi-Plane/PACK 1:/children"
        assert [(item.name, item.is_folder) for item in items] == [("a.pdf", False), ("Sub", True)]

    def test_the_root_has_its_own_address(self):
        seen = []

        def handler(request):
            if request.url.host == "login.microsoftonline.com":
                return httpx.Response(200, json={"access_token": "t", "expires_in": 3600})
            seen.append(str(request.url.path))
            return httpx.Response(200, json={"value": []})

        with self._client(handler) as client:
            assert client.list_folder("b!drive", "") == []
        assert seen == ["/v1.0/drives/b!drive/root/children"]

    def test_a_path_that_leaves_the_library_never_reaches_graph(self):
        def handler(request):
            raise AssertionError("no request expected")

        with self._client(handler) as client:
            with pytest.raises(Exception) as error:
                client.list_folder("b!drive", "a/../b")
        assert getattr(error.value, "code", "") == "invalid_item_name"


def test_a_row_is_a_document_attachment_by_its_source():
    assert is_document_attachment(SimpleNamespace(external_source=DOCUMENT_ATTACHMENT_SOURCE))
    assert not is_document_attachment(SimpleNamespace(external_source=None))
    assert not is_document_attachment(SimpleNamespace(external_source="github"))
