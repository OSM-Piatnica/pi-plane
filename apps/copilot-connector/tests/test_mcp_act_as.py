# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""MCP changes go through the second bot token ("Acts for the person (MCP)") as the signed-in person, always after
the person's yes; creating and deleting is for the project lead; a confirmation code works once."""

import copy
import json
from unittest import mock

import anyio
import pytest

pytest.importorskip("mcp")
import plane_mcp_server as srv  # noqa: E402

from test_access import A, B, LITE  # noqa: E402

# Anna (A) leads the project; Bartek (B) is a member
PROJECT = {"id": "p1", "identifier": "OSM", "name": "Mleczarnia", "project_lead": A}
STATES = [{"id": "s-todo", "name": "To do", "group": "unstarted"},
          {"id": "s-done", "name": "Done", "group": "completed"}]
ITEM = {"id": "i1", "sequence_id": 7, "name": "Etykiety", "state": "s-todo", "priority": "high",
        "assignees": [B], "start_date": None, "target_date": None, "description_html": "<p>Stary</p>",
        "group_assignee_ids": [], "updated_at": "2026-11-20T10:00:00Z"}


class Response:
    def __init__(self, status, data=None):
        self.status_code, self._data, self.text = status, data, json.dumps(data)
        self.headers = {"content-type": "application/json"}

    def json(self):
        return self._data


@pytest.fixture
def plane():
    """A fake Plane behind the HTTP session: records every request with its headers."""
    # hide_after_write: after a save Plane no longer shows the work item to the person (they gave it away)
    store = {"item": copy.deepcopy(ITEM), "requests": [], "comments": 0, "projects": [PROJECT],
             "hide_after_write": False, "hidden": False}

    def request(method, url, params=None, json=None, headers=None, timeout=None):
        path = url[len(srv.API_ROOT):]
        store["requests"].append({"method": method, "path": path, "body": json, "headers": headers or {}})
        if method == "GET":
            if path == "/projects/":
                return Response(200, copy.deepcopy(store["projects"]))
            if path.startswith("/projects/p-public/"):
                return Response(403, {"detail": "You do not have permission"})
            if path == "/projects/p1/work-items/i1/" and store["hidden"]:
                return Response(404, {"detail": "Not found"})
            if path.endswith("/project-members-lite/"):
                return Response(200, LITE)
            if path.endswith("/states/"):
                return Response(200, STATES)
            if path.endswith("/groups/"):
                return Response(200, [])
            if path == "/projects/p1/work-items/":
                return Response(200, [copy.deepcopy(store["item"])] if store["item"] else [])
            if path == "/projects/p1/work-items/i1/":
                return Response(200, copy.deepcopy(store["item"]))
        if method == "PATCH":
            store["item"].update(json)
            store["hidden"] = store["hide_after_write"]
            return Response(200, copy.deepcopy(store["item"]))
        if method == "POST" and path.endswith("/comments/"):
            store["comments"] += 1
            return Response(201, {"id": "c" + str(store["comments"])})
        if method == "POST":
            return Response(201, dict(json, id="i2", sequence_id=8, state=json.get("state", "s-todo")))
        if method == "DELETE":
            store["item"] = None
            return Response(204)
        raise AssertionError((method, path))

    srv._cache.clear()
    srv._used_codes.clear()
    session = mock.Mock(request=request, get=lambda url, **kw: request("GET", url, **kw))
    with mock.patch.object(srv, "_session", session), mock.patch.object(srv, "ALLOW_WRITE", True), \
            mock.patch.object(srv, "PLANE_WRITE_TOKEN", "plane_api_mcp"), mock.patch.object(srv, "AUTH_MODE", "none"), \
            mock.patch.object(srv, "DEV_ACT_AS", "b@x.test"):
        yield store


def call(name, **args):
    async def run():
        result = await srv.build_server().call_tool(name, args)
        return json.loads(result.content[0].text)
    return anyio.run(run)


def as_person(email):
    return mock.patch.object(srv, "DEV_ACT_AS", email)


def writes(store):
    return [r for r in store["requests"] if r["method"] != "GET"]


def test_reads_and_writes_go_as_the_person_with_the_mcp_token(plane):
    prepared = call("prepare_work_item_update", key="OSM-7", priority="pilny")
    call("confirm_work_item_change", confirmation_token=prepared["confirmation_token"])
    assert all(r["headers"] == {"X-Api-Key": "plane_api_mcp", "X-Plane-Act-As": "b@x.test"}
               for r in plane["requests"])
    [patch] = writes(plane)
    assert patch["body"] == {"priority": "urgent"}


def test_the_cache_is_kept_per_person(plane):
    call("list_work_items", project="OSM")
    with as_person("a@x.test"):
        call("list_work_items", project="OSM")
    lists = [r for r in plane["requests"] if r["path"] == "/projects/p1/work-items/"]
    assert [r["headers"]["X-Plane-Act-As"] for r in lists] == ["b@x.test", "a@x.test"]


def test_a_code_works_once(plane):
    prepared = call("prepare_work_item_comment", key="OSM-7", text="Gotowe")
    call("confirm_work_item_change", confirmation_token=prepared["confirmation_token"])
    with pytest.raises(Exception, match="zostal juz uzyty"):
        call("confirm_work_item_change", confirmation_token=prepared["confirmation_token"])
    assert plane["comments"] == 1


def test_a_failed_save_gives_the_code_back(plane):
    prepared = call("prepare_work_item_comment", key="OSM-7", text="Gotowe")
    with mock.patch.object(srv, "_post", side_effect=srv.PlaneError("Brak polaczenia")):
        with pytest.raises(Exception, match="Brak polaczenia"):
            call("confirm_work_item_change", confirmation_token=prepared["confirmation_token"])
    call("confirm_work_item_change", confirmation_token=prepared["confirmation_token"])
    assert plane["comments"] == 1


def test_a_description_changed_meanwhile_is_not_overwritten(plane):
    prepared = call("prepare_work_item_update", key="OSM-7", description="Nowy opis")
    plane["item"]["description_html"] = "<p>Ktos inny dopisal</p>"
    with pytest.raises(Exception, match="'opis'"):
        call("confirm_work_item_change", confirmation_token=prepared["confirmation_token"])
    assert writes(plane) == []


def test_empty_fields_change_nothing(plane):
    result = call("prepare_work_item_update", key="OSM-7", title=" ", description="", priority="", assignees="",
                  start_date="", target_date="")
    assert result["confirmation_required"] is False


@pytest.mark.parametrize(
    ("tool", "args", "message"),
    [
        ("prepare_work_item_update", {"key": "OSM-7", "title": "Nowa nazwa"}, "zmieniac nazwy zadan"),
        ("prepare_work_item_update", {"key": "OSM-7", "assignees": "Anna"}, "przypisanych osob"),
        ("prepare_work_item_create", {"project": "OSM", "title": "Nowe"}, "tworzyc zadania"),
        ("prepare_work_item_delete", {"key": "OSM-7"}, "usuwac zadania"),
    ],
)
def test_a_member_is_told_before_asking_what_only_the_lead_may_do(plane, tool, args, message):
    with pytest.raises(Exception, match="Tylko lider projektu .* moze .*" + message):
        call(tool, **args)


def test_the_lead_creates_a_work_item_after_a_yes(plane):
    with as_person("a@x.test"):
        prepared = call("prepare_work_item_create", project="OSM", title="Nowa etykieta", state="Gotowe",
                        priority="wysoki", assignees="Bartek, me", target_date="31.12.2026")
        assert "utworzył" in prepared["question"] and writes(plane) == []
        created = call("confirm_work_item_change", confirmation_token=prepared["confirmation_token"])
    [post] = writes(plane)
    assert post["path"] == "/projects/p1/work-items/"
    assert post["headers"]["X-Plane-Act-As"] == "a@x.test"
    assert post["body"] == {"name": "Nowa etykieta", "state": "s-done", "priority": "high",
                            "assignees": [B, A], "target_date": "2026-12-31"}
    assert created["created"] is True and created["key"] == "OSM-8"


def test_the_lead_deletes_a_work_item_after_a_yes(plane):
    with as_person("a@x.test"):
        prepared = call("prepare_work_item_delete", key="OSM-7")
        assert "usunął" in prepared["question"] and writes(plane) == []
        deleted = call("confirm_work_item_change", confirmation_token=prepared["confirmation_token"])
    [delete] = writes(plane)
    assert delete["method"] == "DELETE" and delete["path"] == "/projects/p1/work-items/i1/"
    assert deleted["deleted"] is True


def test_a_work_item_changed_meanwhile_is_not_deleted(plane):
    with as_person("a@x.test"):
        prepared = call("prepare_work_item_delete", key="OSM-7")
        plane["item"]["updated_at"] = "2026-11-21T10:00:00Z"
        with pytest.raises(Exception, match="zmienilo sie w miedzyczasie"):
            call("confirm_work_item_change", confirmation_token=prepared["confirmation_token"])
    assert writes(plane) == []


def test_the_code_of_another_person_is_refused(plane):
    prepared = call("prepare_work_item_comment", key="OSM-7", text="x")
    with as_person("a@x.test"), pytest.raises(Exception, match="innemu uzytkownikowi"):
        call("confirm_work_item_change", confirmation_token=prepared["confirmation_token"])
    assert plane["comments"] == 0


def test_not_found_says_who_the_server_acts_for(plane):
    plane["item"]["sequence_id"] = 9
    with pytest.raises(Exception, match="nie jest przypisane do osoby, w ktorej imieniu dziala serwer .b@x.test."):
        call("get_work_item", key="OSM-7")


def test_without_the_mcp_token_the_server_only_reads():
    async def names():
        return {tool.name for tool in await srv.build_server().list_tools()}
    with mock.patch.object(srv, "ALLOW_WRITE", False):
        assert not any(name.startswith(("prepare_", "confirm_")) for name in anyio.run(names))


def test_a_status_code_works_once_even_when_the_state_is_already_there(plane):
    prepared = call("prepare_work_item_state_change", key="OSM-7", new_state="Gotowe")
    call("confirm_work_item_state_change", confirmation_token=prepared["confirmation_token"])
    for _ in range(2):
        with pytest.raises(Exception, match="zostal juz uzyty"):
            call("confirm_work_item_state_change", confirmation_token=prepared["confirmation_token"])
    assert len(writes(plane)) == 1


PUBLIC = {"id": "p-public", "identifier": "PUB", "name": "Publiczny", "project_lead": A}


def project_keys():
    async def run():
        result = await srv.build_server().call_tool("list_projects", {})
        return [json.loads(c.text)["identifier"] for c in result.content]
    return anyio.run(run)


def test_a_public_project_the_person_is_not_a_member_of_is_not_offered(plane):
    # Plane lists public projects to everyone (is_member=False) but refuses their work items (403)
    plane["projects"] = [dict(PROJECT, is_member=True), dict(PUBLIC, is_member=False)]
    assert project_keys() == ["OSM"]
    listed = call("list_work_items")
    assert not [r for r in plane["requests"] if r["path"].startswith("/projects/p-public/")]
    assert listed  # the projects the person belongs to are still listed


@pytest.mark.parametrize("tool, args", [("list_work_items", {"project": "PUB"}),
                                         ("list_work_items", {"project": "publiczny"}),
                                         ("get_work_item", {"key": "PUB-3"})])
def test_asking_for_a_project_the_person_is_not_a_member_of_says_so(plane, tool, args):
    plane["projects"] = [dict(PROJECT, is_member=True), dict(PUBLIC, is_member=False)]
    with pytest.raises(Exception, match=r"PUB \(Publiczny\) istnieje, ale nie jesteś jego członkiem.*OSM"):
        call(tool, **args)
    assert not [r for r in plane["requests"] if r["path"].startswith("/projects/p-public/")]


def test_a_project_that_does_not_exist_is_still_not_found(plane):
    plane["projects"] = [dict(PROJECT, is_member=True), dict(PUBLIC, is_member=False)]
    with pytest.raises(Exception, match="Nie znaleziono projektu 'XYZ'"):
        call("list_work_items", project="XYZ")


def test_without_reading_as_the_person_hidden_projects_are_not_named(plane):
    # read-only bot token: the server must not reveal projects the person cannot see
    plane["projects"] = [dict(PROJECT, is_member=True), dict(PUBLIC, is_member=False)]
    with (mock.patch.object(srv, "ALLOW_WRITE", False),
          mock.patch.object(srv, "_visible_projects", lambda: [dict(PROJECT)]),
          pytest.raises(Exception, match="Nie znaleziono projektu 'PUB'") as error):
        call("list_work_items", project="PUB")
    assert "Publiczny" not in str(error.value)


def test_projects_without_the_flag_stay_visible(plane):
    # an older Plane without 'is_member' in the list: nothing is hidden
    assert project_keys() == ["OSM"]


def test_giving_a_work_item_away_is_a_success_not_an_error(plane):
    # Anna (lead) removes herself; afterwards Plane no longer shows her the work item (404)
    plane["item"]["assignees"] = [A, B]
    with as_person("a@x.test"):
        prepared = call("prepare_work_item_update", key="OSM-7", remove_assignees="Anna")
        plane["hide_after_write"] = True
        result = call("confirm_work_item_change", confirmation_token=prepared["confirmation_token"])
    assert result["success"] is True and result["visible_now"] is False
    assert result["now"]["assignees"] == ["Bartek"]
    assert "nie jest już przypisane do Ciebie" in result["message"]
    assert plane["item"]["assignees"] == [B]


def test_a_status_change_that_hides_the_work_item_is_a_success(plane):
    prepared = call("prepare_work_item_state_change", key="OSM-7", new_state="Done")
    plane["hide_after_write"] = True
    result = call("confirm_work_item_state_change", confirmation_token=prepared["confirmation_token"])
    assert result["success"] is True and result["visible_now"] is False
    assert plane["item"]["state"] == "s-done"


def test_other_errors_after_a_save_are_still_reported(plane):
    prepared = call("prepare_work_item_update", key="OSM-7", priority="pilny")
    with (mock.patch.object(srv, "_get", side_effect=srv.PlaneError("Plane: HTTP 500 - blad serwera")),
          pytest.raises(Exception, match="HTTP 500")):
        call("confirm_work_item_change", confirmation_token=prepared["confirmation_token"])


def raw(name, **args):
    async def run():
        return await srv.build_server().call_tool(name, args)
    return anyio.run(run)


@pytest.mark.parametrize("tool, args", [("list_work_items", {"project": "OSM"}), ("get_work_item", {"key": "OSM-7"}),
                                         ("search_work_items", {"query": "OSM-7"})])
def test_work_items_come_with_links_to_plane(plane, tool, args):
    # Copilot shows these as the sources instead of a fragment of the JSON; the JSON stays first, for the model
    result = raw(tool, **args)
    text, *links = result.content
    assert json.loads(text.text) == result.structured_content
    assert [(link.type, link.name, link.mime_type) for link in links] == [("resource_link", "OSM-7", "text/html")]
    assert links[0].uri.endswith("/issues/" + plane["item"]["id"])
    assert links[0].title.startswith("OSM-7 — ")


def test_results_without_work_items_have_no_links(plane):
    assert {c.type for c in raw("list_projects").content} == {"text"}
