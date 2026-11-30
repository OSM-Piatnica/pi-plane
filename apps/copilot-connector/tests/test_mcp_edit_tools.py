# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""MCP tools that change work items: always two steps (prepare -> the user says yes -> confirm)."""

import copy
import json
from unittest import mock

import anyio
import pytest

pytest.importorskip("mcp")
import plane_mcp_server as srv  # noqa: E402

from test_access import A, B, LITE  # noqa: E402

PROJECT = {"id": "p1", "identifier": "OSM", "name": "Mleczarnia"}
STATES = [{"id": "s-todo", "name": "To do", "group": "unstarted"},
          {"id": "s-prog", "name": "In Progress", "group": "started"},
          {"id": "s-done", "name": "Done", "group": "completed"}]
ITEM = {"id": "i1", "sequence_id": 7, "name": "Etykiety", "state": "s-todo", "priority": "high",
        "assignees": [], "start_date": "2026-11-08", "target_date": None, "description_html": "<p></p>",
        "group_assignee_ids": [], "updated_at": "2026-11-20T10:00:00Z"}


@pytest.fixture
def plane():
    """A fake Plane with one work item; records what the tools write."""
    store = {"item": copy.deepcopy(ITEM), "patches": [], "comments": []}

    def get_all(path, params=None, cap=None):
        if path == "/projects/":
            return [PROJECT]
        if path.endswith("/project-members-lite/"):
            return LITE
        if path.endswith("/states/"):
            return STATES
        if path.endswith("/work-items/"):
            return [copy.deepcopy(store["item"])]
        raise AssertionError(path)

    def get(path, params=None):
        if path == "/projects/p1/work-items/i1/":
            return copy.deepcopy(store["item"])
        if path.endswith("/groups/"):
            return []
        raise AssertionError(path)

    def patch(path, body):
        assert path == "/projects/p1/work-items/i1/"
        store["patches"].append(body)
        store["item"].update(body)
        return copy.deepcopy(store["item"])

    def post(path, body):
        assert path == "/projects/p1/work-items/i1/comments/"
        store["comments"].append(body)
        return {"id": "c1"}

    srv._cache.clear()
    with mock.patch.object(srv, "_get_all", get_all), mock.patch.object(srv, "_get", get), \
            mock.patch.object(srv, "_patch", patch), mock.patch.object(srv, "_post", post), \
            mock.patch.object(srv, "ALLOW_WRITE", True), mock.patch.object(srv, "AUTH_MODE", "none"):
        yield store


def call(name, **args):
    async def run():
        result = await srv.build_server().call_tool(name, args)
        return json.loads(result.content[0].text)
    return anyio.run(run)


def test_write_tools_are_there_only_with_allow_write():
    async def names(allowed):
        with mock.patch.object(srv, "ALLOW_WRITE", allowed):
            return {tool.name for tool in await srv.build_server().list_tools()}

    edit = {"prepare_work_item_update", "prepare_work_item_comment", "confirm_work_item_change",
            "prepare_work_item_state_change", "confirm_work_item_state_change"}
    assert not edit & anyio.run(names, False)
    assert edit <= anyio.run(names, True)


def test_prepare_changes_nothing_and_confirm_saves(plane):
    prepared = call("prepare_work_item_update", key="OSM-7", title="Etykiety v2", priority="Bassa",
                    add_assignees=["anna"], target_date="31.12.2026", description="Linia 1\n<b>2</b>")
    assert plane["patches"] == []
    assert prepared["confirmation_required"] is True
    question = prepared["question"]
    assert "OSM-7" in question and "Etykiety v2" in question and "Wysoki → Niski" in question
    assert "(nikt) → Anna" in question and "brak → 2026-12-31" in question

    done = call("confirm_work_item_change", confirmation_token=prepared["confirmation_token"])
    assert plane["patches"] == [{
        "name": "Etykiety v2",
        "description_html": "<p>Linia 1</p><p>&lt;b&gt;2&lt;/b&gt;</p>",
        "priority": "low",
        "assignees": [A],
        "target_date": "2026-12-31",
    }]
    assert done["success"] is True and done["not_saved"] == []
    assert done["now"]["priority"] == "low" and done["now"]["target_date"] == "2026-12-31"


def test_people_without_polish_letters_and_full_replacement(plane):
    plane["item"]["assignees"] = [A]
    prepared = call("prepare_work_item_update", key="OSM-7", assignees=["Bartek", "c@x.test"])
    call("confirm_work_item_change", confirmation_token=prepared["confirmation_token"])
    assert plane["patches"][-1] == {"assignees": [B, "u-c"]}
    prepared = call("prepare_work_item_update", key="OSM-7", assignees=[], target_date="brak")
    assert "termin" not in prepared["question"]  # it had no date - nothing to clear
    call("confirm_work_item_change", confirmation_token=prepared["confirmation_token"])
    assert plane["patches"][-1] == {"assignees": []}


def test_comment(plane):
    prepared = call("prepare_work_item_comment", key="OSM-7", text="Gotowe do odbioru")
    assert plane["comments"] == [] and "Gotowe do odbioru" in prepared["question"]
    done = call("confirm_work_item_change", confirmation_token=prepared["confirmation_token"])
    assert plane["comments"] == [{"comment_html": "<p>Gotowe do odbioru</p>"}] and done["comment_id"] == "c1"


def test_nothing_to_change(plane):
    result = call("prepare_work_item_update", key="OSM-7", priority="wysoki")
    assert result["confirmation_required"] is False and "nic do zmiany" in result["message"]


@pytest.mark.parametrize(
    ("args", "message"),
    [
        ({"target_date": "jutro"}, "Nie rozpoznano daty"),
        ({"add_assignees": ["kowalski"]}, "Nie ma w projekcie osoby"),
        ({"start_date": "2027-02-01", "target_date": "2027-01-01"}, "nie moze byc wczesniej"),
        ({"priority": "asap"}, "Nieznany priorytet"),
    ],
)
def test_unclear_values_are_refused_before_asking(plane, args, message):
    with pytest.raises(Exception, match=message):
        call("prepare_work_item_update", key="OSM-7", **args)
    assert plane["patches"] == []


def test_a_change_made_meanwhile_stops_the_confirmation(plane):
    prepared = call("prepare_work_item_update", key="OSM-7", priority="low")
    plane["item"]["priority"] = "urgent"  # somebody changed it in Plane in the meantime
    with pytest.raises(Exception, match="zmienilo sie w miedzyczasie"):
        call("confirm_work_item_change", confirmation_token=prepared["confirmation_token"])
    assert plane["patches"] == []


def test_a_forged_or_status_token_is_refused(plane):
    prepared = call("prepare_work_item_update", key="OSM-7", priority="low")
    with pytest.raises(Exception, match="Nieprawidlowy kod"):
        call("confirm_work_item_change", confirmation_token=prepared["confirmation_token"][:-2] + "00")
    status = call("prepare_work_item_state_change", key="OSM-7", new_state="Fatto")
    with pytest.raises(Exception, match="zmiany statusu"):
        call("confirm_work_item_change", confirmation_token=status["confirmation_token"])
    assert plane["patches"] == []


def test_status_names_in_any_plane_language(plane):
    for word in ("Fatto", "Fertig", "Terminé", "Gotowe", "zrobione"):
        prepared = call("prepare_work_item_state_change", key="OSM-7", new_state=word)
        assert prepared["new_state"] == "Done", word
