# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Work items mirrored in Microsoft To Do, both ways, against an in-memory To Do (no network)."""

import json
import uuid
from datetime import date
from unittest.mock import patch
from urllib.parse import parse_qs

import httpx
import pytest

from plane.bgtasks.microsoft_todo_task import _run, stack_microsoft_todo_syncs
from plane.db.models import (
    Issue,
    IssueAssignee,
    IssueGroupAssignee,
    MicrosoftTodoConnection,
    MicrosoftTodoList,
    MicrosoftTodoTask,
    Project,
    ProjectMember,
    State,
    UserGroup,
    UserGroupMember,
    Workflow,
    WorkflowApproval,
    WorkflowFlow,
    WorkspaceMember,
)
from plane.db.models.workflow import WorkflowFlowType
from plane.license.utils.encryption import decrypt_data
from plane.tests.factories import UserFactory, WorkspaceFactory
from plane.utils.microsoft_todo.connection import TodoSettings, store_connection

SETTINGS = TodoSettings(enabled=True, tenant_id=str(uuid.uuid4()), client_id="client", client_secret="secret")


class FakeTodo:
    """Just enough of Entra's token endpoint and Graph's To Do API for the sync."""

    def __init__(self):
        self.lists = {}  # list id -> {"displayName": ..., "tasks": {task id -> task}}
        self.calls = []
        self.refuse_refresh = False
        self.next_refresh_token = "rotated-refresh-token"

    def transport(self):
        return httpx.MockTransport(self.handle)

    def handle(self, request):
        path = request.url.path
        self.calls.append((request.method, path))
        if request.url.host == "login.microsoftonline.com":
            form = parse_qs(request.content.decode())
            assert form["grant_type"] == ["refresh_token"]
            assert "Tasks.ReadWrite" in form["scope"][0]
            if self.refuse_refresh:
                return httpx.Response(400, json={"error": "invalid_grant", "error_description": "secret detail"})
            return httpx.Response(
                200, json={"access_token": "access", "refresh_token": self.next_refresh_token, "expires_in": 3600}
            )
        assert request.headers["Authorization"] == "Bearer access"
        parts = path.split("/")[5:]  # /v1.0/me/todo/lists/<list>/tasks/<task>
        body = json.loads(request.content) if request.content else None
        if parts == [] and request.method == "POST":
            list_id = f"list-{len(self.lists) + 1}"
            self.lists[list_id] = {"displayName": body["displayName"], "tasks": {}}
            return httpx.Response(201, json={"id": list_id, **body})
        list_id = parts[0]
        if list_id not in self.lists:
            return httpx.Response(404, json={"error": {"code": "ErrorItemNotFound"}})
        todo_list = self.lists[list_id]
        if len(parts) == 1:
            if request.method == "PATCH":
                todo_list["displayName"] = body["displayName"]
                return httpx.Response(200, json={"id": list_id})
            if request.method == "DELETE":
                del self.lists[list_id]
                return httpx.Response(204)
        if parts[1:] == ["tasks"]:
            if request.method == "POST":
                task_id = f"task-{uuid.uuid4().hex[:8]}"
                todo_list["tasks"][task_id] = dict(body)
                return httpx.Response(201, json={"id": task_id, **body})
            # Graph answers 400 to a $select naming the title (seen against a real tenant)
            assert "title" not in request.url.params.get("$select", "")
            listed = [
                {
                    "id": tid,
                    "title": t.get("title"),
                    "status": t.get("status", "notStarted"),
                    "importance": t.get("importance", "normal"),
                    "dueDateTime": t.get("dueDateTime"),
                }
                for tid, t in todo_list["tasks"].items()
            ]
            return httpx.Response(200, json={"value": listed})
        task_id = parts[2]
        if task_id not in todo_list["tasks"]:
            return httpx.Response(404, json={"error": {"code": "ErrorItemNotFound"}})
        if parts[3:] == ["linkedResources"] and request.method == "POST":
            todo_list["tasks"][task_id].setdefault("linkedResources", []).append(body)
            return httpx.Response(201, json=body)
        if request.method == "PATCH":
            todo_list["tasks"][task_id].update(body)
            return httpx.Response(200, json={"id": task_id})
        if request.method == "DELETE":
            del todo_list["tasks"][task_id]
            return httpx.Response(204)
        raise AssertionError(f"unexpected {request.method} {path}")

    def tasks(self):
        return [task for todo_list in self.lists.values() for task in todo_list["tasks"].values()]

    def set_due(self, title_start, date_time):
        """The person sets (or with None clears) a due date in To Do, as To Do keeps it: midnight local, in UTC."""
        (task,) = [task for task in self.tasks() if task["title"].startswith(title_start)]
        task["dueDateTime"] = {"dateTime": date_time, "timeZone": "UTC"} if date_time else None

    def due(self, title_start):
        (task,) = [task for task in self.tasks() if task["title"].startswith(title_start)]
        return (task.get("dueDateTime") or {}).get("dateTime", "")[:10] or None

    def add_task(self, list_name, title, *, importance="normal", due=None, status="notStarted"):
        """The person adds a task to a list in To Do themselves."""
        (list_id,) = [lid for lid, entry in self.lists.items() if entry["displayName"] == list_name]
        task_id = f"own-{uuid.uuid4().hex[:8]}"
        task = {"title": title, "status": status, "importance": importance}
        if due:
            task["dueDateTime"] = {"dateTime": due, "timeZone": "UTC"}
        self.lists[list_id]["tasks"][task_id] = task
        return task_id

    def tick_all(self):
        for task in self.tasks():
            task["status"] = "completed"


@pytest.fixture
def todo():
    return FakeTodo()


@pytest.fixture
def workspace(db):
    return WorkspaceFactory()


@pytest.fixture
def project(workspace):
    project = Project.objects.create(name="Produkcja serów", identifier="SER", workspace=workspace)
    State.objects.create(
        name="Todo", color="#000", group="unstarted", default=True, project=project, workspace=workspace
    )
    State.objects.create(name="Gotowe", color="#0f0", group="completed", project=project, workspace=workspace)
    State.objects.create(name="Anulowane", color="#f00", group="cancelled", project=project, workspace=workspace)
    return project


def _member(workspace, project, role=15):
    user = UserFactory()
    WorkspaceMember.objects.create(workspace=workspace, member=user, role=role)
    ProjectMember.objects.create(workspace=workspace, project=project, member=user, role=role, is_active=True)
    return user


@pytest.fixture
def person(workspace, project):
    return _member(workspace, project)


@pytest.fixture
def connection(person):
    return store_connection(person, refresh_token="first-refresh-token", object_id=str(uuid.uuid4()))


def _issue(project, assignee=None, **kwargs):
    issue = Issue.objects.create(
        name=kwargs.pop("name", "Zważyć mleko"), project=project, workspace=project.workspace, **kwargs
    )
    if assignee is not None:
        IssueAssignee.objects.create(issue=issue, assignee=assignee, project=project, workspace=project.workspace)
    return issue


def _sync(connection, todo):
    connection.refresh_from_db()
    with patch("celery.app.task.Task.delay"):
        _run(connection, SETTINGS, transport=todo.transport())
    connection.refresh_from_db()


@pytest.mark.unit
@pytest.mark.django_db
class TestPlaneToTodo:
    def test_an_assigned_work_item_becomes_a_task_in_a_list_of_its_project(self, project, person, connection, todo):
        issue = _issue(project, person, priority="high", target_date=date(2026, 12, 5))

        _sync(connection, todo)

        assert [entry["displayName"] for entry in todo.lists.values()] == ["Pi-Plane · Produkcja serów"]
        (task,) = todo.tasks()
        assert task["title"] == f"SER-{issue.sequence_id} Zważyć mleko"
        assert task["importance"] == "high"
        assert task["status"] == "notStarted"
        assert task["dueDateTime"]["dateTime"].startswith("2026-12-05")
        assert task["linkedResources"][0]["webUrl"].endswith(f"/issues/{issue.id}")
        assert connection.last_synced_at is not None and connection.last_error == ""

    def test_the_due_date_in_todo_is_the_finish_date(self, project, person, connection, todo):
        _issue(project, person, name="Z datą zakończenia", finish_date=date(2026, 12, 7), target_date=date(2026, 12, 9))
        _issue(project, person, name="Tylko termin", target_date=date(2026, 12, 9))

        _sync(connection, todo)

        due = {task["title"].split(" ", 1)[1]: task["dueDateTime"]["dateTime"][:10] for task in todo.tasks()}
        assert due == {"Z datą zakończenia": "2026-12-07", "Tylko termin": "2026-12-09"}

    def test_a_start_date_alone_is_not_shown_as_the_due_date(self, project, person, connection, todo):
        # To Do shows the start date of a task without a due date as its due date
        issue = _issue(project, person, name="Tylko data rozpoczęcia", start_date=date(2026, 11, 18))
        _issue(
            project, person, name="Rozpoczęcie i termin", start_date=date(2026, 12, 10), target_date=date(2026, 12, 23)
        )

        _sync(connection, todo)

        tasks = {task["title"].split(" ", 1)[1]: task for task in todo.tasks()}
        assert tasks["Tylko data rozpoczęcia"].get("dueDateTime") is None
        assert tasks["Tylko data rozpoczęcia"].get("startDateTime") is None
        assert tasks["Rozpoczęcie i termin"]["dueDateTime"]["dateTime"].startswith("2026-12-23")
        assert tasks["Rozpoczęcie i termin"]["startDateTime"]["dateTime"].startswith("2026-12-10")

        # A task sent earlier with the start date loses it at the next sync
        issue.start_date = date(2026, 11, 19)
        issue.save()
        _sync(connection, todo)
        tasks = {task["title"].split(" ", 1)[1]: task for task in todo.tasks()}
        assert tasks["Tylko data rozpoczęcia"].get("dueDateTime") is None

    def test_work_items_of_others_and_cancelled_ones_stay_out(self, workspace, project, person, connection, todo):
        _issue(project, _member(workspace, project), name="Someone else's")
        _issue(project, person, name="Cancelled", state=State.objects.get(project=project, group="cancelled"))

        _sync(connection, todo)

        assert todo.tasks() == []

    def test_a_work_item_assigned_to_a_group_of_the_person_is_theirs(
        self, workspace, project, person, connection, todo
    ):
        group = UserGroup.objects.create(workspace=workspace, name="Mleczarnia")
        UserGroupMember.objects.create(workspace=workspace, group=group, user=person)
        issue = _issue(project)
        IssueGroupAssignee.objects.create(issue=issue, group=group, project=project, workspace=workspace)

        _sync(connection, todo)

        assert len(todo.tasks()) == 1

    def test_an_unchanged_task_is_not_sent_again_and_a_change_is(self, project, person, connection, todo):
        issue = _issue(project, person)
        _sync(connection, todo)
        todo.calls.clear()

        _sync(connection, todo)
        assert [call for call in todo.calls if call[0] in ("POST", "PATCH") and "tasks" in call[1]] == []

        Issue.objects.filter(pk=issue.pk).update(name="Zważyć śmietanę", target_date=date(2027, 1, 2))
        _sync(connection, todo)
        (task,) = todo.tasks()
        assert task["title"].endswith("Zważyć śmietanę")
        assert task["dueDateTime"]["dateTime"].startswith("2027-01-02")

    def test_unassigning_removes_the_task_and_the_empty_list(self, project, person, connection, todo):
        issue = _issue(project, person)
        _sync(connection, todo)

        IssueAssignee.objects.filter(issue=issue).delete(soft=False)
        _sync(connection, todo)

        assert todo.lists == {}
        assert not MicrosoftTodoList.objects.filter(connection=connection).exists()
        assert not MicrosoftTodoTask.all_objects.filter(connection=connection).exists()

    def test_a_deleted_work_item_is_removed(self, project, person, connection, todo):
        issue = _issue(project, person)
        _sync(connection, todo)

        issue.delete()  # soft: soft-deletes the task row too
        MicrosoftTodoTask.objects.filter(issue_id=issue.id).delete()
        _sync(connection, todo)

        assert todo.tasks() == []

    def test_a_list_deleted_in_todo_is_made_again(self, project, person, connection, todo):
        issue = _issue(project, person)
        _sync(connection, todo)
        todo.lists.clear()

        Issue.objects.filter(pk=issue.pk).update(name="Nowa nazwa")
        _sync(connection, todo)  # the update finds the list gone and makes it again at once

        assert len(todo.lists) == 1 and len(todo.tasks()) == 1
        assert todo.tasks()[0]["title"].endswith("Nowa nazwa")

    def test_all_tasks_of_a_list_deleted_in_todo_come_back_in_one_run(self, project, person, connection, todo):
        _issue(project, person, name="Pierwsze")
        _sync(connection, todo)
        todo.lists.clear()
        _issue(project, person, name="Drugie")  # the run has to touch the gone list

        _sync(connection, todo)

        assert len(todo.lists) == 1
        assert sorted(task["title"].split(" ", 1)[1] for task in todo.tasks()) == ["Drugie", "Pierwsze"]

    def test_a_work_item_done_in_plane_is_ticked_off(self, project, person, connection, todo):
        issue = _issue(project, person)
        _sync(connection, todo)

        Issue.objects.filter(pk=issue.pk).update(state=State.objects.get(project=project, group="completed"))
        _sync(connection, todo)

        (task,) = todo.tasks()
        assert task["status"] == "completed"


@pytest.mark.unit
@pytest.mark.django_db
class TestTodoToPlane:
    def test_ticking_off_in_todo_closes_the_work_item_as_the_person(self, project, person, connection, todo):
        issue = _issue(project, person)
        _sync(connection, todo)
        todo.tick_all()

        with patch("plane.utils.microsoft_todo.complete.issue_activity", create=True):
            _sync(connection, todo)

        issue.refresh_from_db()
        assert issue.state.group == "completed"
        assert issue.updated_by_id == person.id
        task = MicrosoftTodoTask.objects.get(issue=issue)
        assert task.completion_handled and task.sent_completed
        assert todo.tasks()[0]["status"] == "completed"

    def test_a_guest_cannot_close_and_the_task_is_unticked(self, workspace, project, connection, todo, person):
        ProjectMember.objects.filter(member=person).update(role=5)
        issue = _issue(project, person)
        _sync(connection, todo)
        todo.tick_all()

        _sync(connection, todo)

        issue.refresh_from_db()
        assert issue.state.group == "unstarted"
        assert todo.tasks()[0]["status"] == "notStarted"

    def test_the_assignee_edit_rule_lets_the_assignee_close(self, workspace, project, connection, todo, person):
        Project.objects.filter(pk=project.pk).update(is_assignee_edit_rule_enabled=True)
        issue = _issue(project, person)
        _sync(connection, todo)
        todo.tick_all()

        _sync(connection, todo)

        issue.refresh_from_db()
        assert issue.state.group == "completed"


def _workflow(project, flow_type):
    Project.objects.filter(pk=project.pk).update(is_workflow_enabled=True)
    workflow = Workflow.objects.create(name="Mleko", project=project, workspace=project.workspace, is_default=True)
    WorkflowFlow.objects.create(
        workflow=workflow,
        project=project,
        workspace=project.workspace,
        source_state=State.objects.get(project=project, group="unstarted"),
        target_state=State.objects.get(project=project, group="completed"),
        flow_type=flow_type,
        allowed_members=[] if flow_type == WorkflowFlowType.APPROVAL else [str(uuid.uuid4())],
    )


@pytest.mark.unit
@pytest.mark.django_db
class TestTodoToPlaneRules:
    def test_the_history_shows_the_person(self, project, person, connection, todo):
        issue = _issue(project, person)
        _sync(connection, todo)
        todo.tick_all()

        with patch("celery.app.task.Task.delay") as delay:
            _run(connection, SETTINGS, transport=todo.transport())

        activity = [call.kwargs for call in delay.call_args_list if call.kwargs.get("type") == "issue.activity.updated"]
        assert activity and activity[0]["actor_id"] == str(person.id) and activity[0]["issue_id"] == str(issue.id)

    def test_a_transition_the_workflow_refuses_is_unticked(self, project, person, connection, todo):
        _workflow(project, WorkflowFlowType.TRANSITION)  # only someone else may make it
        issue = _issue(project, person, state=State.objects.get(project=project, group="unstarted"))
        _sync(connection, todo)
        todo.tick_all()

        _sync(connection, todo)

        issue.refresh_from_db()
        assert issue.state.group == "unstarted"
        assert todo.tasks()[0]["status"] == "notStarted"

    def test_a_transition_that_needs_an_approval_asks_for_one_once(self, project, person, connection, todo):
        _workflow(project, WorkflowFlowType.APPROVAL)
        issue = _issue(project, person, state=State.objects.get(project=project, group="unstarted"))
        _sync(connection, todo)
        todo.tick_all()

        _sync(connection, todo)
        _sync(connection, todo)

        issue.refresh_from_db()
        assert issue.state.group == "unstarted"
        assert WorkflowApproval.objects.filter(issue=issue, requested_by=person).count() == 1
        assert todo.tasks()[0]["status"] == "completed"  # stays ticked off while the approval is pending

    def test_ticked_off_by_one_assignee_it_is_ticked_off_for_the_other(self, workspace, project, person, todo):
        other = _member(workspace, project)
        issue = _issue(project, person)
        IssueAssignee.objects.create(issue=issue, assignee=other, project=project, workspace=workspace)
        mine = store_connection(person, refresh_token="a", object_id="oid-a")
        theirs = store_connection(other, refresh_token="b", object_id="oid-b")
        other_todo = FakeTodo()
        _sync(mine, todo)
        _sync(theirs, other_todo)

        todo.tick_all()
        _sync(mine, todo)
        _sync(theirs, other_todo)

        assert other_todo.tasks()[0]["status"] == "completed"


@pytest.mark.unit
@pytest.mark.django_db
class TestConnection:
    def test_a_rotated_refresh_token_is_kept_encrypted(self, project, person, connection, todo):
        _issue(project, person)
        _sync(connection, todo)

        assert connection.refresh_token != "rotated-refresh-token"
        assert decrypt_data(connection.refresh_token) == "rotated-refresh-token"

    def test_a_refused_refresh_asks_for_a_new_sign_in(self, project, person, connection, todo):
        _issue(project, person)
        todo.refuse_refresh = True

        _sync(connection, todo)

        assert connection.status == MicrosoftTodoConnection.Status.NEEDS_SIGN_IN
        assert "secret detail" not in connection.last_error
        assert todo.lists == {}

    def test_signing_in_again_reconnects(self, person, connection):
        MicrosoftTodoConnection.objects.filter(pk=connection.pk).update(status="needs_sign_in", last_error="x")

        store_connection(person, refresh_token="new", object_id=connection.object_id)

        connection.refresh_from_db()
        assert connection.status == "active" and decrypt_data(connection.refresh_token) == "new"

    def test_a_sign_in_without_a_refresh_token_connects_nobody(self, person):
        assert store_connection(person, refresh_token=None, object_id="oid") is None
        assert not MicrosoftTodoConnection.objects.filter(user=person).exists()


@pytest.mark.unit
@pytest.mark.django_db
class TestSchedule:
    def test_nothing_is_queued_while_the_switch_is_off(self, connection):
        with (
            patch("plane.bgtasks.microsoft_todo_task.get_todo_settings", return_value=TodoSettings(enabled=False)),
            patch("plane.bgtasks.microsoft_todo_task.sync_microsoft_todo.delay") as delay,
        ):
            stack_microsoft_todo_syncs()
        delay.assert_not_called()

    def test_one_sync_per_active_connection(self, workspace, project, connection):
        needs_sign_in = store_connection(_member(workspace, project), refresh_token="r", object_id="o2")
        MicrosoftTodoConnection.objects.filter(pk=needs_sign_in.pk).update(status="needs_sign_in")
        with (
            patch("plane.bgtasks.microsoft_todo_task.get_todo_settings", return_value=SETTINGS),
            patch("plane.bgtasks.microsoft_todo_task.sync_microsoft_todo.delay") as delay,
        ):
            stack_microsoft_todo_syncs()
        delay.assert_called_once_with(str(connection.id))


@pytest.mark.django_db
class TestDueDateFromTodo:
    """A due date the person changes in To Do becomes the work item's finish or due date, as them."""

    def test_a_due_date_set_in_todo_becomes_the_due_date(self, project, person, connection, todo):
        issue = _issue(project, person, start_date=date(2026, 12, 3))
        _sync(connection, todo)
        # 24 December 23:00 UTC is 25 December in Poland, where the person picked it
        todo.set_due(f"SER-{issue.sequence_id}", "2026-12-24T23:00:00.0000000")

        _sync(connection, todo)

        issue.refresh_from_db()
        assert issue.target_date == date(2026, 12, 25) and issue.finish_date is None
        assert issue.updated_by_id == person.id
        assert todo.due(f"SER-{issue.sequence_id}") == "2026-12-25"
        assert MicrosoftTodoTask.objects.get(issue=issue).sent_due == date(2026, 12, 25)

    def test_it_goes_to_the_finish_date_when_that_was_sent(self, project, person, connection, todo):
        issue = _issue(project, person, finish_date=date(2026, 12, 7), target_date=date(2026, 12, 9))
        _sync(connection, todo)
        todo.set_due(f"SER-{issue.sequence_id}", "2026-12-08T23:00:00.0000000")

        _sync(connection, todo)

        issue.refresh_from_db()
        assert issue.finish_date == date(2026, 12, 9) and issue.target_date == date(2026, 12, 9)

    def test_cleared_in_todo_clears_it_in_plane(self, project, person, connection, todo):
        issue = _issue(project, person, target_date=date(2026, 12, 9))
        _sync(connection, todo)
        todo.set_due(f"SER-{issue.sequence_id}", None)

        _sync(connection, todo)

        issue.refresh_from_db()
        assert issue.target_date is None

    def test_a_date_sent_by_plane_is_not_taken_back(self, project, person, connection, todo):
        # To Do keeps the noon Pi-Plane sends as midnight: still the same day, so nothing changes
        issue = _issue(project, person, target_date=date(2026, 12, 9))
        _sync(connection, todo)
        todo.set_due(f"SER-{issue.sequence_id}", "2026-12-09T00:00:00.0000000")
        updated_at = Issue.objects.get(pk=issue.pk).updated_at

        _sync(connection, todo)

        assert Issue.objects.get(pk=issue.pk).updated_at == updated_at

    def test_changed_in_both_pi_plane_wins(self, project, person, connection, todo):
        issue = _issue(project, person, target_date=date(2026, 12, 9))
        _sync(connection, todo)
        todo.set_due(f"SER-{issue.sequence_id}", "2026-12-19T23:00:00.0000000")
        issue.target_date = date(2026, 12, 12)
        issue.save()

        _sync(connection, todo)

        issue.refresh_from_db()
        assert issue.target_date == date(2026, 12, 12)
        assert todo.due(f"SER-{issue.sequence_id}") == "2026-12-12"

    def test_a_guest_cannot_and_todo_gets_pi_planes_date_back(self, workspace, project, connection, todo):
        guest = _member(workspace, project, role=5)
        guest_connection = store_connection(guest, refresh_token="guest-token", object_id=str(uuid.uuid4()))
        issue = _issue(project, guest, target_date=date(2026, 12, 9))
        _sync(guest_connection, todo)
        todo.set_due(f"SER-{issue.sequence_id}", "2026-12-19T23:00:00.0000000")

        _sync(guest_connection, todo)

        issue.refresh_from_db()
        assert issue.target_date == date(2026, 12, 9)
        assert todo.due(f"SER-{issue.sequence_id}") == "2026-12-09"


class TestDueDay:
    @pytest.mark.parametrize(
        "value, expected",
        [
            (None, (True, None)),
            ({"dateTime": "2026-12-24T23:00:00.0000000", "timeZone": "UTC"}, (True, date(2026, 12, 25))),
            ({"dateTime": "2026-12-23T00:00:00.0000000", "timeZone": "UTC"}, (True, date(2026, 12, 23))),
            ({"dateTime": "2026-12-23T12:00:00.0000000", "timeZone": "UTC"}, (True, date(2026, 12, 23))),
            ({"dateTime": "2026-12-23T05:00:00.0000000", "timeZone": "UTC"}, (True, date(2026, 12, 23))),
            ({"dateTime": "2026-12-23T00:00:00", "timeZone": "Pacific Standard Time"}, (False, None)),
            ({"dateTime": "not a date", "timeZone": "UTC"}, (False, None)),
        ],
    )
    def test_the_day_of_a_graph_due_date(self, value, expected):
        from plane.utils.microsoft_todo.client import due_day

        assert due_day(value) == expected


@pytest.mark.django_db
class TestTaskAddedInTodo:
    """A task the person adds to a Pi-Plane list in To Do becomes a work item of that project, assigned to them."""

    LIST = "Pi-Plane · Produkcja serów"

    def test_it_becomes_a_work_item_assigned_to_them(self, project, person, connection, todo):
        _issue(project, person)
        _sync(connection, todo)
        task_id = todo.add_task(self.LIST, "Raport działania", importance="high", due="2026-12-30T23:00:00.0000000")

        _sync(connection, todo)

        issue = Issue.issue_objects.get(project=project, name="Raport działania")
        assert list(issue.assignees.all()) == [person]
        assert issue.created_by_id == person.id
        assert issue.priority == "high" and issue.target_date == date(2026, 12, 31)
        assert (issue.external_source, issue.external_id) == ("microsoft_todo", task_id)
        # The same task in To Do, now with the work item's number and link
        (list_id,) = todo.lists
        task = todo.lists[list_id]["tasks"][task_id]
        assert task["title"] == f"SER-{issue.sequence_id} Raport działania"
        assert task["linkedResources"][0]["webUrl"].endswith(f"/issues/{issue.id}")
        assert MicrosoftTodoTask.objects.get(issue=issue).task_id == task_id

    def test_made_once_and_then_synced_like_the_others(self, project, person, connection, todo):
        _issue(project, person)
        _sync(connection, todo)
        todo.add_task(self.LIST, "Raport działania")
        _sync(connection, todo)

        _sync(connection, todo)
        todo.tick_all()
        _sync(connection, todo)

        (issue,) = Issue.issue_objects.filter(project=project, name="Raport działania")
        assert issue.state.group == "completed"
        assert len(todo.tasks()) == 2

    def test_a_guest_cannot_and_the_task_stays_as_it_is(self, workspace, project, todo):
        guest = _member(workspace, project, role=5)
        guest_connection = store_connection(guest, refresh_token="guest-token", object_id=str(uuid.uuid4()))
        _issue(project, guest)
        _sync(guest_connection, todo)
        task_id = todo.add_task(self.LIST, "Notatka gościa")

        _sync(guest_connection, todo)
        _sync(guest_connection, todo)

        assert not Issue.issue_objects.filter(name="Notatka gościa").exists()
        (list_id,) = todo.lists
        assert todo.lists[list_id]["tasks"][task_id]["title"] == "Notatka gościa"
        assert MicrosoftTodoList.objects.get(connection=guest_connection).ignored_task_ids == [task_id]

    def test_a_list_holding_their_own_tasks_is_not_deleted(self, workspace, project, todo):
        guest = _member(workspace, project, role=5)
        guest_connection = store_connection(guest, refresh_token="guest-token", object_id=str(uuid.uuid4()))
        issue = _issue(project, guest)
        _sync(guest_connection, todo)
        todo.add_task(self.LIST, "Notatka gościa")
        IssueAssignee.objects.filter(issue=issue).delete()

        _sync(guest_connection, todo)

        assert [entry["displayName"] for entry in todo.lists.values()] == [self.LIST]
        assert [task["title"] for task in todo.tasks()] == ["Notatka gościa"]

    def test_one_ticked_off_already_is_left_alone(self, project, person, connection, todo):
        _issue(project, person)
        _sync(connection, todo)
        todo.add_task(self.LIST, "Już zrobione", status="completed")

        _sync(connection, todo)

        assert not Issue.issue_objects.filter(name="Już zrobione").exists()

    def test_tasks_in_other_lists_are_never_taken(self, project, person, connection, todo):
        _issue(project, person)
        _sync(connection, todo)
        todo.lists["private"] = {
            "displayName": "Zakupy",
            "tasks": {"own-1": {"title": "Mleko", "status": "notStarted"}},
        }

        _sync(connection, todo)

        assert not Issue.issue_objects.filter(name="Mleko").exists()
        assert todo.lists["private"]["tasks"]["own-1"]["title"] == "Mleko"
