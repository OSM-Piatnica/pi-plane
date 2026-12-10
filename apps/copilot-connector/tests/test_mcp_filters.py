# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""MCP filters and names that understand every Plane language (the names themselves: test_labels.py)."""

import json
from unittest import mock

import anyio
import pytest

import plane_labels

pytest.importorskip("mcp")
import plane_mcp_server as srv  # noqa: E402

from test_access import A, LITE  # noqa: E402

PROJECT = {"id": "p1", "identifier": "OSM", "name": "Mleczarnia"}
STATES = [{"id": "s-todo", "name": "To do", "group": "unstarted"},
          {"id": "s-prog", "name": "In Progress", "group": "started"},
          {"id": "s-back", "name": "Backlog", "group": "backlog"}]
ITEMS = [
    {"id": "i1", "sequence_id": 1, "name": "Weryfikacja poprawności", "state": "s-todo", "priority": "medium",
     "assignees": [A], "group_assignee_ids": [], "updated_at": "2026-11-20"},
    {"id": "i2", "sequence_id": 2, "name": "Prace nad serwerem", "state": "s-prog", "priority": "high",
     "assignees": [A], "group_assignee_ids": [], "updated_at": "2026-11-21"},
    {"id": "i3", "sequence_id": 3, "name": "Bez przypisu", "state": "s-prog", "priority": "high",
     "assignees": [], "group_assignee_ids": [], "updated_at": "2026-11-22"},
]


@pytest.fixture(autouse=True)
def no_fetched_labels(tmp_path):
    """Only the translations shipped with the connector (no plane_labels.json fetched from an instance)."""
    with mock.patch.object(plane_labels, "LABELS_FILE", tmp_path / "plane_labels.json"):
        plane_labels._cache.update({"mtime": None, "data": None})
        yield


def test_fold_ignores_case_polish_letters_and_separators():
    assert srv._fold("Klaudiusz Zwierciadłowski") == srv._fold("klaudiusz.zwierciadlowski") == "klaudiusz zwierciadlowski"
    assert srv._words_in("Zwierciadlowski Klaudiusz", "klaudiusz.zwierciadlowski@x.test")
    assert len(srv._fold_chars("Zażółć gęślą")) == len("Zażółć gęślą")


def list_items(**filters):
    async def run():
        result = await srv.build_server().call_tool("list_work_items", {"project": "OSM", **filters})
        return json.loads(result.content[0].text)

    def get_all(path, params=None, cap=None):
        return {"/projects/": [PROJECT]}.get(path) or (
            LITE if path.endswith("/project-members-lite/") else STATES if path.endswith("/states/") else ITEMS)

    srv._cache.clear()
    with mock.patch.object(srv, "_get_all", get_all), mock.patch.object(srv, "_get", lambda p, params=None: []), \
            mock.patch.object(srv, "AUTH_MODE", "none"):
        return anyio.run(run)


@pytest.mark.parametrize(
    ("filters", "keys"),
    [
        ({"assignee": "Anna"}, ["OSM-2", "OSM-1"]),
        ({"assignee": "brak"}, ["OSM-3"]),
        ({"state": "W trakcie", "priority": "wysoki"}, ["OSM-3", "OSM-2"]),
        ({"state": "In corso", "priority": "Alta"}, ["OSM-3", "OSM-2"]),
        ({"state": "in bearbeitung", "priority": "Hoch", "assignee": "anna"}, ["OSM-2"]),
        ({"state": "Do zrobienia", "priority": "Średni"}, ["OSM-1"]),
        ({"state": "w toku", "assignee": "brak"}, ["OSM-3"]),
    ],
)
def test_filters_in_any_language(filters, keys):
    result = list_items(**filters)
    assert [row["key"] for row in result["items"]] == keys
    assert "state_labels" not in (result["items"] or [{}])[0]  # the names come once, in 'labels'
    if keys:
        assert result["labels"]["states"]


def test_unknown_values_say_what_there_is():
    with pytest.raises(Exception, match="Nie ma statusu 'Pending'.*Dostepne"):
        list_items(state="Pending")
    with pytest.raises(Exception, match="'Wysoki' to priorytet"):
        list_items(state="Wysoki")
    with pytest.raises(Exception, match="Nieznany priorytet"):
        list_items(priority="asap")
