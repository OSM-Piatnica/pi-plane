# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""'Me' and 'nobody' in every Plane language, the note about other people's work items, and answers in the
language of the person asking."""

import json
from types import SimpleNamespace
from unittest import mock

import anyio
import pytest

pytest.importorskip("mcp")
import plane_labels  # noqa: E402
import plane_mcp_server as srv  # noqa: E402
from mcp.server.mcpserver.exceptions import ToolError  # noqa: E402

from test_access import A, B, LITE, fake_get  # noqa: E402

PROJECT = {"id": "p1", "identifier": "OSM", "name": "Mleczarnia"}
# as Plane returns them with expand=assignees
ANNA = {"id": A, "email": "a@x.test", "display_name": "Anna", "first_name": "Anna", "last_name": "Nowak"}
BARTEK = {"id": B, "email": "b@x.test", "display_name": "Bartek", "first_name": "Bartek", "last_name": "Kos"}
ITEMS = [
    {"id": "i1", "sequence_id": 1, "name": "Anny", "created_by": B, "assignees": [ANNA], "group_assignee_ids": []},
    {"id": "i2", "sequence_id": 2, "name": "Bartka", "created_by": B, "assignees": [BARTEK],
     "group_assignee_ids": []},
    {"id": "i3", "sequence_id": 3, "name": "Magazynu", "created_by": B, "assignees": [],
     "group_assignee_ids": ["g-1"]},
    {"id": "i4", "sequence_id": 4, "name": "Niczyje", "created_by": B, "assignees": [], "group_assignee_ids": []},
]
BEN = {"id": "u-ben", "email": "ben@x.test", "display_name": "ben.smith", "first_name": "Ben", "last_name": "Smith",
       "role": 15, "is_active": True, "is_bot": False}


def keys(result):
    return sorted(row["key"] for row in result["items"])


@pytest.fixture
def plane():
    """Plane with one project; `as_person(email)` signs that person in, `members` can be extended."""
    state = {"emails": frozenset(), "members": list(LITE)}

    def fake_get_all(path, params=None, cap=None):
        if path == "/projects/":
            return [PROJECT]
        if path.endswith("/project-members-lite/"):
            return state["members"]
        if path.endswith("/work-items/"):
            return ITEMS
        if path.endswith("/states/"):
            return []
        raise AssertionError(path)

    def as_person(email):
        srv._cache.clear()
        state["emails"] = frozenset({email}) if email else frozenset()

    token = SimpleNamespace(claims={"oid": "oid"})
    srv._cache.clear()
    with mock.patch.object(srv, "_get_all", fake_get_all), \
            mock.patch.object(srv, "_get", lambda path, params=None: fake_get("x" + path, params)), \
            mock.patch.object(srv, "resolve_user_emails", lambda oid: state["emails"]), \
            mock.patch.object(srv, "AUTH_MODE", "entra"), mock.patch.object(srv, "VISIBILITY", "project"), \
            mock.patch.object(srv, "ALLOW_WRITE", True), mock.patch.object(srv, "DEV_ACT_AS", ""), \
            mock.patch.object(srv, "get_access_token", lambda: token):
        state["as_person"] = as_person
        yield state


def call(name, **arguments):
    """An MCP tool, called as an MCP client calls it."""
    try:
        result = anyio.run(srv.build_server().call_tool, name, arguments)
    except ToolError as error:
        raise srv.PlaneError(str(error)) from error
    return json.loads("".join(c.text for c in result.content if c.type == "text"))


def list_items(**arguments):
    return call("list_work_items", project="OSM", **arguments)


# --------------------------------------------------------------------------- #
# "Me" and "nobody"
# --------------------------------------------------------------------------- #

def test_every_plane_language_has_words_for_me_and_nobody():
    languages = set(plane_labels.all_languages())
    assert languages <= set(srv.SELF_WORDS)
    assert languages <= set(srv.NOBODY_WORDS)
    assert all(srv.SELF_WORDS[lang] and srv.NOBODY_WORDS[lang] for lang in languages)
    # a word must not mean both 'me' and 'nobody'
    assert not srv._SELF & srv._UNASSIGNED_WORDS


@pytest.mark.parametrize(
    "word",
    ["me", "ME", "Me", "ja", "mnie", "Mnie", "przypisane do mnie", "ich", "mir", "moi", "yo", "io", "eu", "mim",
     "ik", "já", "mne", "mňa", "ben", "saya", "tôi", "toi", "я", "меня", "мені", "аз", "我", "私", "自分", "나",
     "მე"],
)
def test_me_in_any_plane_language_lists_the_persons_work_items(plane, word):
    plane["as_person"]("a@x.test")
    assert keys(list_items(assignee=word)) == ["OSM-1"]


def test_me_includes_work_items_assigned_through_a_group(plane):
    plane["as_person"]("c@x.test")
    assert keys(list_items(assignee="ja")) == ["OSM-3"]
    plane["as_person"]("b@x.test")
    assert keys(list_items(assignee="moi")) == ["OSM-2", "OSM-3"]


@pytest.mark.parametrize("word", ["nikt", "none", "niemand", "personne", "nadie", "nessuno", "никто", "无", "なし"])
def test_nobody_in_any_plane_language_lists_work_items_without_people_or_groups(plane, word):
    plane["as_person"]("a@x.test")
    assert keys(list_items(assignee=word)) == ["OSM-4"]


def test_names_still_filter_by_person(plane):
    plane["as_person"]("a@x.test")
    assert keys(list_items(assignee="Bartek")) == ["OSM-2"]
    assert keys(list_items(assignee="nowak")) == ["OSM-1"]


def test_a_member_with_that_name_wins_over_me(plane):
    plane["members"].append(BEN)
    ben_item = {"id": "i5", "sequence_id": 5, "name": "Bena", "created_by": B, "assignees": [BEN],
                "group_assignee_ids": []}
    plane["as_person"]("a@x.test")
    with mock.patch.object(srv, "_get_all", lambda path, params=None, cap=None:
                           ITEMS + [ben_item] if path.endswith("/work-items/")
                           else [PROJECT] if path == "/projects/" else plane["members"]):
        srv._cache.clear()
        assert keys(list_items(assignee="Ben")) == ["OSM-5"]


def test_me_without_a_signed_in_person_says_so(plane):
    plane["as_person"](None)
    # 'everyone': without a signed-in person the projects are still listed, so the filter itself must refuse
    with mock.patch.object(srv, "VISIBILITY", "everyone"), pytest.raises(srv.PlaneError, match="Nie wiem, kim jestes"):
        list_items(assignee="me")


@pytest.mark.parametrize("word, expected", [("ich", B), ("мене", B), ("我", B), ("ja", B)])
def test_assigning_understands_me_in_any_language(plane, word, expected):
    plane["as_person"]("b@x.test")
    assert srv._person_id(PROJECT, word) == expected


@pytest.mark.parametrize("word", ["niemand", "nikt", "nobody", "никто"])
def test_assigning_understands_nobody_in_any_language(word):
    assert srv._people_refs(word) == []


# --------------------------------------------------------------------------- #
# Asking about another person's work items, while seeing only one's own
# --------------------------------------------------------------------------- #

def test_every_plane_language_has_the_note_about_other_peoples_work_items():
    assert set(plane_labels.all_languages()) <= set(srv.OTHERS_NOTE)
    assert all(member and lead for member, lead in srv.OTHERS_NOTE.values())


def test_a_member_asking_about_someone_else_is_told_they_see_only_their_own(plane):
    plane["as_person"]("a@x.test")
    assert list_items(assignee="Bartek", language="pl")["note"] == "Nie mam dostępu do zadań nieprzypisanych do ciebie."


def test_the_project_lead_is_also_told_they_see_unassigned_work_items(plane):
    plane["as_person"]("b@x.test")
    with mock.patch.dict(PROJECT, {"project_lead": B}):
        result = list_items(assignee="Anna", language="pl")
    assert result["note"] == ("Nie mam dostępu do zadań nieprzypisanych do ciebie. "
                              "Jako lider projektu widzisz zadania przypisane do ciebie oraz nieprzypisane.")


@pytest.mark.parametrize(
    "language, expected",
    [("de", "de"), ("DE", "de"), ("de-AT", "de"), ("pt_BR", "pt-BR"), ("pt", "pt-BR"), ("uk", "ua"),
     ("zh", "zh-CN"), ("zh-TW", "zh-TW"), (None, "en"), ("xx", "en")],
)
def test_the_note_is_in_the_users_language(plane, language, expected):
    plane["as_person"]("a@x.test")
    assert list_items(assignee="Bartek", language=language)["note"] == srv.OTHERS_NOTE[expected][0]


@pytest.mark.parametrize("assignee", ["ja", "me", "Anna", "a@x.test", "nikt", "none", "Nieznajomy"])
def test_no_note_when_asking_about_oneself_nobody_or_an_unknown_person(plane, assignee):
    plane["as_person"]("a@x.test")
    assert "note" not in list_items(assignee=assignee)


def test_no_note_when_everybody_sees_every_work_item(plane):
    plane["as_person"]("a@x.test")
    with mock.patch.object(srv, "ALLOW_WRITE", False):
        assert "note" not in list_items(assignee="Bartek")


# --------------------------------------------------------------------------- #
# Answers in the language of the person asking
# --------------------------------------------------------------------------- #

def test_a_member_is_told_who_the_lead_is(plane):
    plane["as_person"]("a@x.test")
    with mock.patch.dict(PROJECT, {"project_lead": B}), \
            pytest.raises(srv.PlaneError, match=r"Tylko lider projektu OSM \(Mleczarnia\) \(Bartek\)"):
        call("prepare_work_item_create", project="OSM", title="Nowe")


def test_every_error_tells_the_assistant_to_answer_in_the_users_language(plane):
    plane["as_person"]("a@x.test")
    with pytest.raises(srv.PlaneError) as error:
        list_items(state="nie-ma-takiego")
    assert str(error.value).count("[Note for the assistant:") == 1
    assert str(error.value).endswith(srv.PlaneError.LANGUAGE_HINT)


@pytest.mark.parametrize("language, name", [("en", "English"), ("de", "German"), ("pt_BR", "Brazilian Portuguese")])
def test_an_error_names_the_users_language_when_it_is_known(language, name):
    assert str(srv.PlaneError("x", language)).endswith("[Note for the assistant: reply to the user in " + name + ".]")


def test_an_unknown_language_does_not_guess_english():
    assert str(srv.PlaneError("x", "xx")).endswith(srv.PlaneError.LANGUAGE_HINT)
    assert str(srv.PlaneError(str(srv.PlaneError("x", "de")))).count("[Note for the assistant:") == 1


def test_the_server_tells_the_assistant_to_answer_in_the_users_language():
    assert "Always answer in the language the user writes in" in srv.INSTRUCTIONS


def test_every_tool_takes_the_users_language():
    tools = anyio.run(srv.build_server().list_tools)
    assert tools
    for tool in tools:
        assert "language" in tool.input_schema["properties"], tool.name
        assert "language" not in tool.input_schema.get("required", []), tool.name
        assert "language - " in tool.description, tool.name


def test_a_refusal_names_the_language_given_to_the_tool(plane):
    plane["as_person"]("a@x.test")
    with mock.patch.dict(PROJECT, {"project_lead": B}), pytest.raises(srv.PlaneError) as error:
        call("prepare_work_item_create", project="OSM", title="Nowe", language="en")
    assert str(error.value).endswith("[Note for the assistant: reply to the user in English.]")
    assert "Bartek" in str(error.value)
    # the language holds only for that call
    assert srv._REPLY_LANGUAGE.get() is None
    assert str(srv.PlaneError("x")).endswith(srv.PlaneError.LANGUAGE_HINT)


def test_an_error_of_list_work_items_names_the_language_given_to_it(plane):
    plane["as_person"]("a@x.test")
    with pytest.raises(srv.PlaneError) as error:
        list_items(state="nie-ma-takiego", language="de")
    assert str(error.value).endswith("[Note for the assistant: reply to the user in German.]")


def test_a_tool_called_without_language_still_works(plane):
    plane["as_person"]("a@x.test")
    assert keys(list_items(assignee="me")) == ["OSM-1"]
    assert [row["key"] for row in call("search_work_items", query="Anny")["results"]] == ["OSM-1"]


def test_the_note_comes_first_with_an_instruction_for_the_assistant(plane):
    plane["as_person"]("a@x.test")
    result = list_items(assignee="Bartek", language="en")
    assert list(result)[:2] == ["note", "note_for_assistant"]
    assert result["note_for_assistant"] == srv.OTHERS_NOTE_INSTRUCTION


def test_without_a_project_every_visible_project_is_listed(plane):
    plane["as_person"]("a@x.test")
    result = call("list_work_items", assignee="me")
    assert keys(result) == ["OSM-1"]
    assert result["project"] == "OSM (Mleczarnia)"
    assert "note" in call("list_work_items", assignee="Bartek", language="en")


def test_without_a_project_each_project_gets_its_own_note(plane):
    plane["as_person"]("a@x.test")
    other = {"id": "p2", "identifier": "MKT", "name": "Marketing"}
    projects = [PROJECT, other]
    with mock.patch.object(srv, "_visible_projects", lambda: projects), \
            mock.patch.object(srv, "_visible_items", lambda proj: ITEMS if proj is PROJECT else []):
        result = call("list_work_items", assignee="Bartek", language="en")
    assert result["project"] == "all projects"
    # the same note everywhere is given once
    assert result["note"] == srv.OTHERS_NOTE["en"][0]
    # a lead of one project gets the note of each project
    with mock.patch.object(srv, "_visible_projects", lambda: projects),             mock.patch.object(srv, "_visible_items", lambda proj: ITEMS if proj is PROJECT else []),             mock.patch.dict(other, {"project_lead": A}):
        result = call("list_work_items", assignee="Bartek", language="en")
    assert result["note"].startswith("OSM (Mleczarnia): I don't have access")
    assert "MKT (Marketing): " in result["note"] and srv.OTHERS_NOTE["en"][1] in result["note"]


def test_an_unknown_state_in_every_project_is_still_an_error(plane):
    plane["as_person"]("a@x.test")
    with pytest.raises(srv.PlaneError):
        call("list_work_items", state="nie-ma-takiego")
