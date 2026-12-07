# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""What a bot token for MCP lets a person do (the token acts as the person in the X-Plane-Act-As header).

On top of the person's own permissions in Plane, which still apply to every request:

- a person sees and changes only the work items assigned to them, directly or through a group they belong to;
- the project lead also sees and changes the work items nobody is assigned to;
- everybody may change the state, priority, description and dates of those work items and comment on them;
- the project lead may also rename them, change who they are assigned to, create work items and delete them;
- besides work items the token reads only what is needed to work with them: projects, states, labels, members
  and groups. Everything else is refused.

A work item outside the person's reach answers 404, as if it did not exist, so the token does not reveal it.
"""

# Python imports
import re
from dataclasses import dataclass

# Django imports
from django.db.models import Q

# Third party imports
from rest_framework.exceptions import NotFound, PermissionDenied

# Module imports
from plane.db.models import Issue, IssueAssignee, IssueGroupAssignee, Project
from plane.utils.user_groups import group_ids_of_user

# What every person may change in a work item they are assigned to
MEMBER_FIELDS = frozenset({"state", "priority", "description_html", "start_date", "target_date"})
# What the project lead may also change, and set when creating a work item
LEAD_FIELDS = MEMBER_FIELDS | {"name", "assignees", "group_assignee_ids"}
COMMENT_FIELDS = frozenset({"comment_html"})
# What a work item read may expand: nothing that shows another work item (parent, sub-items, relations)
EXPANDABLE = frozenset({"assignees", "state", "labels"})

ROUTE_MESSAGE = (
    "Bot tokens for MCP can only read projects and the person's own work items, change them and add comments."
)
LEAD_ONLY_MESSAGE = "Only the project lead can create and delete work items with a bot token for MCP."
NOT_FOUND_MESSAGE = "Work item not found."
FIELDS_MESSAGE = "With a bot token for MCP you can change only: {allowed}. Not allowed: {refused}."
EXPAND_MESSAGE = "With a bot token for MCP a work item can expand only: {allowed}."
BODY_MESSAGE = "The request body must be a JSON object."

READ, LIST, CREATE, ITEM_READ, UPDATE, DELETE, COMMENT = (
    "read",
    "list",
    "create",
    "item_read",
    "update",
    "delete",
    "comment",
)

_UUID = r"[0-9a-fA-F-]{36}"
_WORKSPACE = r"^/api/v1/workspaces/[^/]+/"
_PROJECT = _WORKSPACE + rf"projects/(?P<project_id>{_UUID})/"
_ITEMS = _PROJECT + r"(?:work-items|issues)/"
_ITEM = _ITEMS + rf"(?P<issue_id>{_UUID})/"

# (method, path, what the request is); a request matching none of them is refused
ROUTES = [
    ("GET", re.compile(_WORKSPACE + r"projects/$"), READ),
    ("GET", re.compile(_WORKSPACE + r"(?:members|members-lite)/$"), READ),
    ("GET", re.compile(_PROJECT + r"$"), READ),
    ("GET", re.compile(_PROJECT + rf"(?:states|labels)/(?:{_UUID}/)?$"), READ),
    ("GET", re.compile(_PROJECT + r"(?:members|project-members|project-members-lite)/$"), READ),
    ("GET", re.compile(_PROJECT + r"groups/$"), READ),
    ("GET", re.compile(_ITEMS + r"$"), LIST),
    ("POST", re.compile(_ITEMS + r"$"), CREATE),
    ("GET", re.compile(_ITEM + r"$"), ITEM_READ),
    ("PATCH", re.compile(_ITEM + r"$"), UPDATE),
    ("DELETE", re.compile(_ITEM + r"$"), DELETE),
    ("GET", re.compile(_ITEM + rf"comments/(?:{_UUID}/)?$"), ITEM_READ),
    ("POST", re.compile(_ITEM + r"comments/$"), COMMENT),
]


@dataclass(frozen=True)
class ActAs:
    """Set on the request by the API key authentication when a bot token for MCP acts as ``person``."""

    person: object
    workspace: object


def _route(method, path):
    method = "GET" if method in ("HEAD", "OPTIONS") else method
    for route_method, pattern, kind in ROUTES:
        if route_method == method:
            match = pattern.match(path)
            if match:
                return kind, match.groupdict()
    return None, {}


def is_project_lead(person, project) -> bool:
    return project is not None and project.project_lead_id == person.id


def visible_work_items_q(person, project) -> Q:
    """The work items of ``project`` the person may see and change with a bot token for MCP."""
    direct = IssueAssignee.objects.filter(
        assignee_id=person.id, issue__project_id=project.id, deleted_at__isnull=True
    ).values("issue_id")
    visible = Q(id__in=direct)
    groups = group_ids_of_user(project.workspace_id, person.id)
    if groups:
        visible |= Q(
            id__in=IssueGroupAssignee.objects.filter(
                group_id__in=groups, issue__project_id=project.id, deleted_at__isnull=True
            ).values("issue_id")
        )
    if is_project_lead(person, project):
        anyone = IssueAssignee.objects.filter(issue__project_id=project.id, deleted_at__isnull=True).values("issue_id")
        any_group = IssueGroupAssignee.objects.filter(issue__project_id=project.id, deleted_at__isnull=True).values(
            "issue_id"
        )
        visible |= ~Q(id__in=anyone) & ~Q(id__in=any_group)
    return visible


def scope_work_items(request, queryset, project_id):
    """``queryset`` of work items narrowed to what the person may see, when the request comes with a bot token for
    MCP; unchanged for any other request."""
    act_as = getattr(request, "plane_act_as", None)
    if act_as is None:
        return queryset
    project = _project(act_as, project_id)
    if project is None:
        return queryset.none()
    return queryset.filter(visible_work_items_q(act_as.person, project))


def _project(act_as, project_id):
    return (
        Project.objects.filter(pk=project_id, workspace_id=act_as.workspace.id)
        .only("id", "workspace_id", "project_lead_id")
        .first()
    )


def _body(request):
    data = request.data
    if not isinstance(data, dict):
        raise PermissionDenied(BODY_MESSAGE)
    return data


def _check_fields(data, allowed):
    refused = sorted(set(data) - allowed)
    if refused:
        raise PermissionDenied(FIELDS_MESSAGE.format(allowed=", ".join(sorted(allowed)), refused=", ".join(refused)))


def _check_expand(request):
    wanted = {part.strip() for part in (request.query_params.get("expand") or "").split(",") if part.strip()}
    if wanted - EXPANDABLE:
        raise PermissionDenied(EXPAND_MESSAGE.format(allowed=", ".join(sorted(EXPANDABLE))))


def check_request(request, act_as):
    """Refuse what a bot token for MCP may not do as this person. Raises PermissionDenied or NotFound."""
    kind, params = _route(request.method, request.path)
    if kind is None:
        raise PermissionDenied(ROUTE_MESSAGE)
    if kind == READ:
        return
    if kind in (LIST, ITEM_READ):
        _check_expand(request)

    project = _project(act_as, params["project_id"])
    if project is None:
        # Plane answers for a project that is not there (or not in this workspace)
        return
    person = act_as.person
    lead = is_project_lead(person, project)

    if kind == LIST:
        # narrowed in the view (scope_work_items)
        return
    if kind == CREATE:
        if not lead:
            raise PermissionDenied(LEAD_ONLY_MESSAGE)
        _check_fields(_body(request), LEAD_FIELDS)
        return

    visible = (
        Issue.objects.filter(pk=params["issue_id"], project_id=project.id)
        .filter(visible_work_items_q(person, project))
        .exists()
    )
    if not visible:
        raise NotFound(NOT_FOUND_MESSAGE)
    if kind == UPDATE:
        _check_fields(_body(request), LEAD_FIELDS if lead else MEMBER_FIELDS)
    elif kind == DELETE:
        if not lead:
            raise PermissionDenied(LEAD_ONLY_MESSAGE)
    elif kind == COMMENT:
        _check_fields(_body(request), COMMENT_FIELDS)
