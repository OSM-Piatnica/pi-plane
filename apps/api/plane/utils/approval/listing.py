# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""
The workspace list of acceptances for the Approvals app (roadmap step C6, ``docs/approvals-app.md``).

One person sees, in one workspace:

* **waiting** ("Waiting for my approval"): acceptances in which a step of mine can be approved now;
* **owned** ("Owned by me"): acceptances I own, as an assignee of the work item, directly or through a group;
* **all**: every acceptance they may see.

"May see" follows the work item lists: the acceptances of the projects the person is an active member of, and in a
project that does not show guests everything, a guest sees only the work items they created. A guest still finds the
acceptances they approve a step of or are assigned to, as the acceptance endpoints allow (decision 3: guests can be
approvers). Archived and soft-deleted work items and projects never take part.

The stage of a card is the status of the acceptance (``preparation``, ``in_approval``, ``corrections_requested``,
``approved``). The status of a step is read from the state group of its sub-item, which the engine keeps in step with
the workflow (started: can be approved now, completed: approved, unstarted: waits for another step or is paused), so
no card needs the engine run for it.

The number of queries does not depend on the number of acceptances: the list, its count, the counts of the sections
and of the stages, and one query for the steps of the page.
"""

import datetime
import re
import uuid

from django.contrib.postgres.aggregates import ArrayAgg
from django.contrib.postgres.fields import ArrayField
from django.db.models import Count, F, OuterRef, Q, Subquery, UUIDField, Value
from django.db.models.functions import Coalesce

from plane.db.models import (
    Approval,
    ApprovalStatus,
    ApprovalStep,
    ApprovalVersion,
    Issue,
    IssueAssignee,
    IssueGroupAssignee,
    ProjectMember,
)
from plane.utils.focus import visible_issues_q
from plane.utils.user_groups import group_ids_of_user

SECTIONS = ("all", "waiting", "owned")
STAGES = tuple(ApprovalStatus.values)
# The order of the columns of the board: the life of an acceptance
STAGE_ORDER = (
    ApprovalStatus.PREPARATION.value,
    ApprovalStatus.IN_APPROVAL.value,
    ApprovalStatus.CORRECTIONS_REQUESTED.value,
    ApprovalStatus.APPROVED.value,
)
ORDERINGS = ("due", "-updated", "name")

DEFAULT_LIMIT = 50
MAX_LIMIT = 200
MAX_SEARCH_LENGTH = 100

# "ACC-12": the key of a work item
_KEY_RE = re.compile(r"^([A-Za-z0-9]{1,12})-(\d{1,9})$")


class ListingError(Exception):
    """A query parameter that cannot be used; ``code`` names it."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


# --- Pure parts: the parameters ------------------------------------------------------------------------------------


def clamp_limit(raw):
    """The page size asked for, within 1 and ``MAX_LIMIT``; ``DEFAULT_LIMIT`` when unreadable."""
    try:
        value = int(raw)
    except (TypeError, ValueError):
        return DEFAULT_LIMIT
    return max(1, min(MAX_LIMIT, value))


def clamp_offset(raw):
    """The number of acceptances to skip; 0 when unreadable or negative."""
    try:
        return max(0, int(raw))
    except (TypeError, ValueError):
        return 0


def parse_search(raw):
    """``(text, key)``: the search text, trimmed and cut, and ``(identifier, sequence_id)`` when it reads as a key."""
    text = (raw or "").strip()[:MAX_SEARCH_LENGTH]
    match = _KEY_RE.match(text)
    return text, ((match.group(1).upper(), int(match.group(2))) if match else None)


def _uuid(raw, name):
    try:
        return uuid.UUID(str(raw))
    except (TypeError, ValueError, AttributeError):
        raise ListingError(f"invalid_{name}", f"The {name} must be an id.")


def _date(raw, name):
    try:
        return datetime.date.fromisoformat(str(raw))
    except (TypeError, ValueError):
        raise ListingError(f"invalid_{name}", f"The {name} must be a date as YYYY-MM-DD.")


def parse_filters(params):
    """
    The filters of a request (a mapping of query parameters) as a dict, or a ``ListingError`` for the first one that
    cannot be used. Empty values are left out. Keys: ``section``, ``stages``, ``owner``, ``approver``, ``project``,
    ``due_from``, ``due_to``, ``overdue``, ``search``, ``order_by``.
    """

    def get(name):
        value = params.get(name)
        return value.strip() if isinstance(value, str) and value.strip() else None

    filters = {"section": get("section") or "all", "order_by": get("order_by") or "due"}
    if filters["section"] not in SECTIONS:
        raise ListingError("invalid_section", "Unknown section.")
    if filters["order_by"] not in ORDERINGS:
        raise ListingError("invalid_order_by", "Unknown order.")

    stages = [value for value in (get("stage") or "").split(",") if value]
    if any(value not in STAGES for value in stages):
        raise ListingError("invalid_stage", "Unknown stage.")
    filters["stages"] = list(dict.fromkeys(stages))

    for name in ("owner", "approver", "project"):
        if get(name):
            filters[name] = _uuid(get(name), name)
    for name in ("due_from", "due_to"):
        if get(name):
            filters[name] = _date(get(name), name)
    if filters.get("due_from") and filters.get("due_to") and filters["due_from"] > filters["due_to"]:
        raise ListingError("invalid_due_range", "The first due date is after the last.")
    filters["overdue"] = (get("overdue") or "").lower() in ("1", "true")

    text, _ = parse_search(get("search"))
    if text:
        filters["search"] = text
    return filters


def step_status(state_group):
    """The status of a step from the state group of its sub-item: ``approved``, ``available`` or ``waiting``."""
    if state_group == "completed":
        return "approved"
    if state_group == "started":
        return "available"
    return "waiting"


# --- The queries ---------------------------------------------------------------------------------------------------


def visible_approvals(user, workspace):
    """The acceptances the person may see (see the module text). Two queries to build, none to run."""
    in_my_projects = ProjectMember.objects.filter(
        workspace_id=workspace.id,
        member=user,
        is_active=True,
        project__deleted_at__isnull=True,
        project__archived_at__isnull=True,
    ).values("project_id")
    takes_part = Q(
        pk__in=ApprovalStep.objects.filter(
            approver=user, workspace_id=workspace.id, issue__deleted_at__isnull=True, approval__deleted_at__isnull=True
        ).values("approval__issue_id")
    ) | Q(pk__in=IssueAssignee.objects.filter(assignee=user, deleted_at__isnull=True).values("issue_id"))
    issues = Issue.issue_objects.filter(workspace_id=workspace.id, project_id__in=in_my_projects).filter(
        visible_issues_q(user, workspace.id) | takes_part
    )
    return Approval.objects.filter(workspace_id=workspace.id, issue_id__in=issues.values("pk"))


def waiting_q(user):
    """A Q (on Approval) for the acceptances in which a step of the person can be approved now."""
    return Q(
        pk__in=ApprovalStep.objects.filter(
            approver=user, issue__state__group="started", issue__deleted_at__isnull=True
        ).values("approval_id")
    )


def owned_q(user, workspace_id):
    """A Q (on Approval) for the acceptances the person owns, directly or through one of their groups."""
    q = Q(issue_id__in=IssueAssignee.objects.filter(assignee=user, deleted_at__isnull=True).values("issue_id"))
    group_ids = group_ids_of_user(workspace_id, user.id)
    if group_ids:
        q |= Q(
            issue_id__in=IssueGroupAssignee.objects.filter(
                group_id__in=list(group_ids), deleted_at__isnull=True
            ).values("issue_id")
        )
    return q


def apply_filters(queryset, user, owned, filters, today, with_stage=True):
    """
    Narrows a queryset of ``visible_approvals`` by the section and the filters of ``parse_filters``. ``owned`` is
    ``owned_q`` of the person, built once by the caller (it reads their groups).
    """
    section = filters["section"]
    if section == "waiting":
        queryset = queryset.filter(waiting_q(user))
    elif section == "owned":
        queryset = queryset.filter(owned)

    if with_stage and filters["stages"]:
        queryset = queryset.filter(status__in=filters["stages"])
    if "project" in filters:
        queryset = queryset.filter(project_id=filters["project"])
    if "owner" in filters:
        queryset = queryset.filter(
            issue_id__in=IssueAssignee.objects.filter(assignee_id=filters["owner"], deleted_at__isnull=True).values(
                "issue_id"
            )
        )
    if "approver" in filters:
        queryset = queryset.filter(
            pk__in=ApprovalStep.objects.filter(approver_id=filters["approver"], issue__deleted_at__isnull=True).values(
                "approval_id"
            )
        )
    if "due_from" in filters:
        queryset = queryset.filter(issue__target_date__gte=filters["due_from"])
    if "due_to" in filters:
        queryset = queryset.filter(issue__target_date__lte=filters["due_to"])
    if filters["overdue"]:
        queryset = queryset.filter(issue__target_date__lt=today).exclude(status=ApprovalStatus.APPROVED)

    if "search" in filters:
        text, key = parse_search(filters["search"])
        match = Q(issue__name__icontains=text) | Q(document__name__icontains=text)
        if key:
            match |= Q(project__identifier__iexact=key[0], issue__sequence_id=key[1])
        queryset = queryset.filter(match)
    return queryset


def order(queryset, order_by):
    """The queryset in the order asked for; ties are broken by the name and id, so a page never repeats a card."""
    if order_by == "-updated":
        return queryset.order_by("-updated_at", "id")
    if order_by == "name":
        return queryset.order_by("issue__name", "id")
    return queryset.order_by(F("issue__target_date").asc(nulls_last=True), "issue__name", "id")


def _owner_ids():
    return Coalesce(
        Subquery(
            IssueAssignee.objects.filter(issue_id=OuterRef("issue_id"), deleted_at__isnull=True)
            .values("issue_id")
            .annotate(ids=ArrayAgg("assignee_id", distinct=True))
            .values("ids")
        ),
        Value([], output_field=ArrayField(UUIDField())),
    )


def _version_count():
    return Coalesce(
        Subquery(
            ApprovalVersion.objects.filter(approval_id=OuterRef("pk"))
            .order_by()
            .values("approval_id")
            .annotate(n=Count("pk"))
            .values("n")
        ),
        Value(0),
    )


def section_counts(user, owned, queryset):
    """``{"all", "waiting", "owned"}``: the size of each section among the acceptances the person may see."""
    return queryset.aggregate(
        all=Count("pk"),
        waiting=Count("pk", filter=waiting_q(user)),
        owned=Count("pk", filter=owned),
    )


def stage_counts(queryset):
    """``{stage: number}`` for every stage, zero for those without acceptances."""
    counts = {stage: 0 for stage in STAGE_ORDER}
    for row in queryset.order_by().values("status").annotate(n=Count("pk")):
        counts[row["status"]] = row["n"]
    return counts


def _present(approval, steps, user_id):
    issue = approval.issue
    version = approval.current_version
    document_version = version.document_version if version else None
    document = approval.document
    rows = [
        {
            "id": str(step.id),
            "name": step.name,
            "approver_id": str(step.approver_id) if step.approver_id else None,
            "due_date": step.issue.target_date,
            "status": step_status(step.issue.state.group if step.issue.state_id else None),
        }
        for step in steps
    ]
    return {
        "id": str(approval.id),
        "issue_id": str(issue.id),
        "project_id": str(approval.project_id),
        "project_identifier": approval.project.identifier,
        "sequence_id": issue.sequence_id,
        "name": issue.name,
        "status": approval.status,
        "due_date": issue.target_date,
        "created_at": approval.created_at,
        "updated_at": approval.updated_at,
        "owner_ids": sorted(str(owner_id) for owner_id in approval.owner_ids),
        "current_version": version.number if version else None,
        "version_count": approval.version_count,
        "document": (
            {
                "id": str(document.id),
                "name": document.name,
                "mime_type": (document_version.mime_type if document_version else None) or document.mime_type,
                "version_number": document_version.number if document_version else None,
            }
            if document and document_version
            else None
        ),
        "steps": rows,
        "step_count": len(rows),
        "approved_step_count": sum(1 for row in rows if row["status"] == "approved"),
        "my_available_step_ids": [
            row["id"] for row in rows if row["status"] == "available" and row["approver_id"] == str(user_id)
        ],
    }


def present(queryset, user, offset, limit):
    """
    The acceptances of an ordered queryset, from ``offset`` for ``limit`` of them, as dicts for the cards: the work
    item (key, name, due date), the stage, the owners, the current version, the file of the latest version, and the
    steps with their status. Two queries.
    """
    approvals = list(
        queryset.select_related("issue", "project", "document", "current_version__document_version").annotate(
            owner_ids=_owner_ids(), version_count=_version_count()
        )[offset : offset + limit]
    )
    steps = {}
    for step in (
        ApprovalStep.objects.filter(
            approval_id__in=[approval.id for approval in approvals], issue__deleted_at__isnull=True
        )
        .select_related("issue__state")
        .order_by("sort_order", "created_at")
    ):
        steps.setdefault(step.approval_id, []).append(step)
    return [_present(approval, steps.get(approval.id, []), user.id) for approval in approvals]
