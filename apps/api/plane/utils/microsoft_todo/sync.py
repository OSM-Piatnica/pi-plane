# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""
Mirrors one person's work items in their Microsoft To Do, both ways. See ``docs/microsoft-todo.md``.

Pi-Plane → To Do: every work item assigned to the person (directly or through a group they belong to) is a task in a
list of its project, "Pi-Plane · <project>". A task is only sent again when what it shows changes in Pi-Plane; a
work item that is no longer theirs (unassigned, cancelled, deleted, archived, or they left the project) is removed,
and so is a list left empty.

To Do → Pi-Plane: a task ticked off in To Do moves its work item to the project's done state, as the person
(``complete.py``). When Pi-Plane does not let them close it, the task is unticked again.
"""

import hashlib
import json
import logging
from dataclasses import dataclass

from django.conf import settings
from django.db.models import Q
from django.utils import timezone

from plane.db.models import (
    Issue,
    IssueAssignee,
    IssueGroupAssignee,
    MicrosoftTodoConnection,
    MicrosoftTodoList,
    MicrosoftTodoTask,
    ProjectMember,
    StateGroup,
    WorkspaceMember,
)
from plane.utils.email_i18n import translate, user_language
from plane.utils.user_groups import group_ids_of_user

from .client import TodoNotFoundError
from .complete import Outcome, complete_as

logger = logging.getLogger("plane.worker")

LIST_PREFIX = "Pi-Plane · "
# Graph takes at most 255 characters for a title or a list name
MAX_TITLE = 255
# Due and start dates are days; noon UTC is the same day in every time zone people work in
DATE_TIME = "{date}T12:00:00.0000000"
IMPORTANCE = {"urgent": "high", "high": "high", "medium": "normal", "low": "low", "none": "normal"}


@dataclass
class SyncResult:
    created: int = 0
    updated: int = 0
    removed: int = 0
    closed_in_plane: int = 0
    reopened_in_todo: int = 0


# ---------------------------------------------------------------------------------------------- what should be there


def assigned_issues(user):
    """The work items that belong in the person's To Do: assigned to them, directly or through one of their groups."""
    workspace_ids = WorkspaceMember.objects.filter(member=user, is_active=True).values_list("workspace_id")
    memberships = ProjectMember.objects.filter(
        member=user,
        is_active=True,
        workspace_id__in=workspace_ids,
        project__archived_at__isnull=True,
        project__deleted_at__isnull=True,
    ).values_list("project_id", "workspace_id")
    project_ids = {project_id for project_id, _ in memberships}
    if not project_ids:
        return Issue.objects.none()

    assigned = Q(id__in=IssueAssignee.objects.filter(assignee=user, project_id__in=project_ids).values_list("issue_id"))
    group_ids = set()
    for workspace_id in {workspace_id for _, workspace_id in memberships}:
        group_ids |= group_ids_of_user(workspace_id, user.id)
    if group_ids:
        assigned |= Q(
            id__in=IssueGroupAssignee.objects.filter(group_id__in=group_ids, project_id__in=project_ids).values_list(
                "issue_id"
            )
        )
    return (
        Issue.issue_objects.filter(assigned, project_id__in=project_ids)
        .exclude(state__group=StateGroup.CANCELLED.value)
        .select_related("project", "state", "workspace")
        .distinct()
    )


def issue_url(issue):
    web_url = (settings.WEB_URL or "").rstrip("/")
    return f"{web_url}/{issue.workspace.slug}/projects/{issue.project_id}/issues/{issue.id}"


def list_name(project):
    return f"{LIST_PREFIX}{project.name}"[:MAX_TITLE]


def build_task(issue, language):
    """The To Do task of a work item, as Graph takes it (without the link, which is only sent when it is created)."""
    identifier = f"{issue.project.identifier}-{issue.sequence_id}"
    details = [issue.project.name]
    if issue.state is not None:
        details.append(issue.state.name)
    if issue.priority and issue.priority != "none":
        details.append(translate(language, f"priority.{issue.priority}"))
    done = issue.state is not None and issue.state.group == StateGroup.COMPLETED.value
    task = {
        "title": f"{identifier} {issue.name}"[:MAX_TITLE],
        "body": {"contentType": "text", "content": f"{' · '.join(details)}\n{issue_url(issue)}"},
        "importance": IMPORTANCE.get(issue.priority, "normal"),
        "status": "completed" if done else "notStarted",
        # The finish date ("Data zakończenia"); a work item without one falls back to its due date ("Termin")
        "dueDateTime": _date(issue.finish_date or issue.target_date),
        "startDateTime": _date(issue.start_date),
    }
    return task


def _date(value):
    return {"dateTime": DATE_TIME.format(date=value.isoformat()), "timeZone": "UTC"} if value else None


def fingerprint(task, list_id):
    return hashlib.sha256(json.dumps([list_id, task], sort_keys=True, default=str).encode()).hexdigest()


def _linked_resource(issue):
    identifier = f"{issue.project.identifier}-{issue.sequence_id}"
    return [{"webUrl": issue_url(issue), "applicationName": "Pi-Plane", "displayName": identifier}]


# ---------------------------------------------------------------------------------------------- the sync


class TodoSync:
    """One run for one person. ``client`` is a TodoClient acting as them."""

    def __init__(self, connection, client):
        self.connection = connection
        self.user = connection.user
        self.client = client
        self.language = user_language(self.user)
        self.result = SyncResult()

    def run(self):
        issues = {issue.id: issue for issue in assigned_issues(self.user)}
        # Inbound first: what the person ticked off counts before Pi-Plane's view is sent out again
        self.pull_completions(issues)
        self.push(issues)
        self.remove_empty_lists()
        self.connection.last_synced_at = timezone.now()
        self.connection.last_error = ""
        self.connection.save(update_fields=["last_synced_at", "last_error", "updated_at"], disable_auto_set_user=True)
        return self.result

    # ------------------------------------------------------------------ To Do → Pi-Plane

    def pull_completions(self, issues):
        """Close in Pi-Plane what the person ticked off in To Do since Pi-Plane last sent it as open."""
        pending = MicrosoftTodoTask.objects.filter(
            connection=self.connection, sent_completed=False, completion_handled=False
        ).select_related("todo_list", "issue", "issue__state", "issue__project", "issue__workspace")
        by_list = {}
        for task in pending:
            by_list.setdefault(task.todo_list, []).append(task)
        for todo_list, tasks in by_list.items():
            try:
                ticked = self.client.completed_task_ids(todo_list.list_id)
            except TodoNotFoundError:
                # The person deleted the list: push() makes it again
                MicrosoftTodoList.objects.filter(pk=todo_list.pk).delete(soft=False)
                continue
            for task in tasks:
                if task.task_id not in ticked:
                    continue
                issue = issues.get(task.issue_id)
                if issue is None:
                    continue  # no longer theirs: push() removes the task
                outcome = complete_as(self.user, issue)
                if outcome is Outcome.DONE:
                    self.result.closed_in_plane += 1
                    issue.refresh_from_db()
                    issues[issue.id] = issue
                    task.completion_handled = True
                    task.save(update_fields=["completion_handled", "updated_at"], disable_auto_set_user=True)
                elif outcome is Outcome.APPROVAL_REQUESTED:
                    # Stays ticked off in To Do while the approval is pending; acted on once
                    task.completion_handled = True
                    task.save(update_fields=["completion_handled", "updated_at"], disable_auto_set_user=True)
                else:
                    # Pi-Plane does not let them close it: untick it, so To Do does not say it is done
                    self._untick(task)

    def _untick(self, task):
        try:
            self.client.update_task(task.todo_list.list_id, task.task_id, {"status": "notStarted"})
            self.result.reopened_in_todo += 1
        except TodoNotFoundError:
            task.delete(soft=False)

    # ------------------------------------------------------------------ Pi-Plane → To Do

    def push(self, issues):
        lists = {item.project_id: item for item in MicrosoftTodoList.objects.filter(connection=self.connection)}
        # all_objects: deleting a work item soft-deletes these rows too, and their tasks still have to go
        known = {
            task.issue_id: task
            for task in MicrosoftTodoTask.all_objects.filter(connection=self.connection).select_related("todo_list")
        }

        for issue_id, task in list(known.items()):
            if issue_id not in issues or task.deleted_at is not None:
                self._remove(task)
                known.pop(issue_id)

        for issue in issues.values():
            todo_list = lists.get(issue.project_id)
            if todo_list is None:
                todo_list = self._make_list(issue.project)
                lists[issue.project_id] = todo_list
            elif todo_list.display_name != list_name(issue.project):
                self._rename_list(todo_list, issue.project)
            payload = build_task(issue, self.language)
            digest = fingerprint(payload, todo_list.list_id)
            task = known.get(issue.id)
            if task is not None and task.todo_list_id != todo_list.id:
                self._remove(task)
                task = None
            if task is None:
                made = self._create(issue, todo_list, payload, digest)
            elif task.fingerprint != digest:
                made = self._update(task, issue, todo_list, payload, digest)
            else:
                made = True
            if not made:
                # The list is gone in To Do (the person deleted it): make a new one and put the task in it now
                todo_list = self._make_list(issue.project)
                lists[issue.project_id] = todo_list
                self._create(issue, todo_list, payload, fingerprint(payload, todo_list.list_id))

    def _make_list(self, project):
        name = list_name(project)
        list_id = self.client.create_list(name)
        return MicrosoftTodoList.objects.create(
            connection=self.connection, project=project, list_id=list_id, display_name=name
        )

    def _rename_list(self, todo_list, project):
        name = list_name(project)
        try:
            self.client.rename_list(todo_list.list_id, name)
        except TodoNotFoundError:
            pass  # gone: the tasks in it are made again in a new list on the next run
        todo_list.display_name = name
        todo_list.save(update_fields=["display_name", "updated_at"], disable_auto_set_user=True)

    def _create(self, issue, todo_list, payload, digest):
        body = {key: value for key, value in payload.items() if value is not None}
        body["linkedResources"] = _linked_resource(issue)
        try:
            task_id = self.client.create_task(todo_list.list_id, body)
        except TodoNotFoundError:
            # The person deleted the list in To Do (its tasks went with it)
            MicrosoftTodoList.objects.filter(pk=todo_list.pk).delete(soft=False)
            return False
        MicrosoftTodoTask.all_objects.update_or_create(
            connection=self.connection,
            issue=issue,
            defaults={
                "todo_list": todo_list,
                "task_id": task_id,
                "fingerprint": digest,
                "sent_completed": payload["status"] == "completed",
                "completion_handled": False,
                "deleted_at": None,
            },
        )
        self.result.created += 1
        return True

    def _update(self, task, issue, todo_list, payload, digest):
        try:
            self.client.update_task(todo_list.list_id, task.task_id, payload)
        except TodoNotFoundError:
            # The person deleted the task in To Do: it comes back, as the work item is still theirs
            task.delete(soft=False)
            return self._create(issue, todo_list, payload, digest)
        task.fingerprint = digest
        task.sent_completed = payload["status"] == "completed"
        # Sent as open again (reopened in Pi-Plane): a new tick in To Do counts again
        if not task.sent_completed:
            task.completion_handled = False
        task.save(
            update_fields=["fingerprint", "sent_completed", "completion_handled", "updated_at"],
            disable_auto_set_user=True,
        )
        self.result.updated += 1
        return True

    def _remove(self, task):
        try:
            self.client.delete_task(task.todo_list.list_id, task.task_id)
        except TodoNotFoundError:
            pass
        task.delete(soft=False)
        self.result.removed += 1

    def remove_empty_lists(self):
        for todo_list in MicrosoftTodoList.objects.filter(connection=self.connection):
            if MicrosoftTodoTask.all_objects.filter(todo_list=todo_list).exists():
                continue
            try:
                self.client.delete_list(todo_list.list_id)
            except TodoNotFoundError:
                pass
            todo_list.delete(soft=False)


def connections_to_sync():
    return MicrosoftTodoConnection.objects.filter(
        status=MicrosoftTodoConnection.Status.ACTIVE, user__is_active=True, user__is_bot=False
    )
