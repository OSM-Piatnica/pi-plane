# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# Modified by Okręgowa Spółdzielnia Mleczarska w Piątnicy in 2026.
# See the LICENSE file for details.

# Django imports
from django.contrib.postgres.aggregates import ArrayAgg
from django.contrib.postgres.fields import ArrayField
from django.db.models import Q, UUIDField, Value, QuerySet, OuterRef, Subquery
from django.db.models.functions import Coalesce

# Module imports
from plane.utils.date_buckets import BUCKET_FIELDS, BUCKETS, bucket_case, week_start_for_request
from plane.utils.user_groups import group_assignee_ids_annotation
from plane.utils.raci import raci_annotation
from plane.db.models import (
    Cycle,
    Issue,
    Label,
    Module,
    Project,
    ProjectMember,
    State,
    WorkspaceMember,
    IssueAssignee,
    ModuleIssue,
    IssueLabel,
)
from plane.utils.epic_ancestor import EpicAncestor
from typing import Optional, Dict, Tuple, Any, Union, List

# Grouping by the nearest Epic above a work item. The field is an annotation: it is added only where a grouping
# asks for it, because the walk up the parent chain runs once per row.
EPIC_GROUP_FIELD = "epic_id"


def issue_queryset_grouper(
    queryset: QuerySet[Issue],
    group_by: Optional[str],
    sub_group_by: Optional[str],
    request=None,
) -> QuerySet[Issue]:
    FIELD_MAPPER: Dict[str, str] = {
        "label_ids": "labels__id",
        "assignee_ids": "assignees__id",
        "module_ids": "issue_module__module_id",
        # Never a grouping: listed so that the annotation below is always added
        "group_assignee_ids": "issue_group_assignee__group_id",
        # Never a grouping either: without an entry a list that is not grouped (group_by None) would skip it
        "raci": "issue_raci__group_id",
    }

    GROUP_FILTER_MAPPER: Dict[str, Q] = {
        "assignees__id": Q(issue_assignee__deleted_at__isnull=True),
        "labels__id": Q(label_issue__deleted_at__isnull=True),
        "issue_module__module_id": Q(issue_module__deleted_at__isnull=True),
    }

    for group_key in [group_by, sub_group_by]:
        if group_key in GROUP_FILTER_MAPPER:
            queryset = queryset.filter(GROUP_FILTER_MAPPER[group_key])

    issue_assignee_subquery = Subquery(
        IssueAssignee.objects.filter(
            issue_id=OuterRef("pk"),
            deleted_at__isnull=True,
        )
        .values("issue_id")
        .annotate(arr=ArrayAgg("assignee_id", distinct=True))
        .values("arr")
    )

    issue_module_subquery = Subquery(
        ModuleIssue.objects.filter(
            issue_id=OuterRef("pk"),
            deleted_at__isnull=True,
            module__archived_at__isnull=True,
        )
        .values("issue_id")
        .annotate(arr=ArrayAgg("module_id", distinct=True))
        .values("arr")
    )

    issue_label_subquery = Subquery(
        IssueLabel.objects.filter(issue_id=OuterRef("pk"), deleted_at__isnull=True)
        .values("issue_id")
        .annotate(arr=ArrayAgg("label_id", distinct=True))
        .values("arr")
    )

    annotations_map: Dict[str, Tuple[str, Q]] = {
        "assignee_ids": Coalesce(issue_assignee_subquery, Value([], output_field=ArrayField(UUIDField()))),
        "group_assignee_ids": group_assignee_ids_annotation(),
        "raci": raci_annotation(),
        "label_ids": Coalesce(issue_label_subquery, Value([], output_field=ArrayField(UUIDField()))),
        "module_ids": Coalesce(issue_module_subquery, Value([], output_field=ArrayField(UUIDField()))),
    }

    default_annotations: Dict[str, Any] = {}

    for key, expression in annotations_map.items():
        if FIELD_MAPPER.get(key) in {group_by, sub_group_by}:
            continue
        default_annotations[key] = expression

    week_start = None
    for bucket_name, date_field in BUCKET_FIELDS.items():
        if bucket_name in {group_by, sub_group_by}:
            # one lookup for the list, however many bucket annotations it has
            week_start = week_start_for_request(request) if week_start is None else week_start
            default_annotations[bucket_name] = bucket_case(date_field, week_start=week_start)

    if "schedule_date" in {group_by, sub_group_by}:
        # the day a work item is placed on in a calendar of the planned work: its finish, else its start
        default_annotations["schedule_date"] = Coalesce("finish_date", "start_date")

    if EPIC_GROUP_FIELD in {group_by, sub_group_by}:
        default_annotations[EPIC_GROUP_FIELD] = EpicAncestor()

    return queryset.annotate(**default_annotations)


def issue_on_results(
    issues: QuerySet[Issue],
    group_by: Optional[str],
    sub_group_by: Optional[str],
) -> List[Dict[str, Any]]:
    FIELD_MAPPER: Dict[str, str] = {
        "labels__id": "label_ids",
        "assignees__id": "assignee_ids",
        "issue_module__module_id": "module_ids",
    }

    original_list: List[str] = ["assignee_ids", "group_assignee_ids", "raci", "label_ids", "module_ids"]

    required_fields: List[str] = [
        "id",
        "name",
        "state_id",
        "sort_order",
        "completed_at",
        "estimate_point",
        "priority",
        "start_date",
        "target_date",
        "finish_date",
        "dates_initialized",
        "due_date_at_completion",
        "date_mode",
        "is_external_wait",
        "duration",
        "sequence_id",
        "project_id",
        "parent_id",
        "cycle_id",
        "sub_issues_count",
        "created_at",
        "updated_at",
        "created_by",
        "updated_by",
        "attachment_count",
        "link_count",
        "is_draft",
        "archived_at",
        "type_id",
        "state__group",
    ]

    if group_by in FIELD_MAPPER:
        original_list.remove(FIELD_MAPPER[group_by])
        original_list.append(group_by)

    if sub_group_by in FIELD_MAPPER:
        original_list.remove(FIELD_MAPPER[sub_group_by])
        original_list.append(sub_group_by)

    # annotations of issue_queryset_grouper that a grouped list reads the group of a row from
    for group_key in (group_by, sub_group_by):
        if group_key == "schedule_date" or group_key in BUCKET_FIELDS:
            required_fields.append(group_key)

    if EPIC_GROUP_FIELD in {group_by, sub_group_by}:
        required_fields.append(EPIC_GROUP_FIELD)

    required_fields.extend(original_list)
    return list(issues.values(*required_fields))


def issue_group_values(
    field: str,
    slug: str,
    project_id: Optional[str] = None,
    filters: Dict[str, Any] = {},
    queryset: Optional[QuerySet] = None,
    user: Optional[Any] = None,
) -> List[Union[str, Any]]:
    if not project_id and user is None:
        raise ValueError("issue_group_values needs a project_id or a user")

    # Project-scoped keys come from the given project, workspace-wide ones from the user's projects
    project_ids = (
        [project_id]
        if project_id
        else ProjectMember.objects.filter(workspace__slug=slug, member=user, is_active=True).values("project_id")
    )

    if field == "state_id":
        queryset = State.objects.filter(is_triage=False, workspace__slug=slug, project_id__in=project_ids)
        return list(queryset.values_list("id", flat=True))

    if field == "labels__id":
        queryset = Label.objects.filter(workspace__slug=slug, project_id__in=project_ids).values_list("id", flat=True)
        return list(queryset) + ["None"]

    if field == "assignees__id":
        if project_id:
            return list(
                ProjectMember.objects.filter(workspace__slug=slug, project_id=project_id, is_active=True).values_list(
                    "member_id", flat=True
                )
            )
        return list(
            WorkspaceMember.objects.filter(workspace__slug=slug, is_active=True).values_list("member_id", flat=True)
        )

    if field == "issue_module__module_id":
        queryset = Module.objects.filter(workspace__slug=slug, project_id__in=project_ids).values_list("id", flat=True)
        return list(queryset) + ["None"]

    if field == "cycle_id":
        queryset = Cycle.objects.filter(workspace__slug=slug, project_id__in=project_ids).values_list("id", flat=True)
        return list(queryset) + ["None"]

    if field == "project_id":
        return list(Project.objects.filter(workspace__slug=slug, id__in=project_ids).values_list("id", flat=True))

    if field == "priority":
        return ["low", "medium", "high", "urgent", "none"]

    if field == "state__group":
        return ["backlog", "unstarted", "started", "completed", "cancelled"]

    if field == "target_date":
        queryset = queryset.values_list("target_date", flat=True).distinct()
        if project_id:
            return list(queryset.filter(project_id=project_id))
        else:
            return list(queryset)

    if field == "finish_date":
        queryset = queryset.values_list("finish_date", flat=True).distinct()
        if project_id:
            return list(queryset.filter(project_id=project_id))
        else:
            return list(queryset)

    if field in BUCKET_FIELDS:
        return list(BUCKETS)

    if field == "schedule_date":
        queryset = queryset.annotate(schedule_date=Coalesce("finish_date", "start_date")).values_list(
            "schedule_date", flat=True
        )
        if project_id:
            queryset = queryset.filter(project_id=project_id)
        return list(queryset.distinct())

    if field == "start_date":
        queryset = queryset.values_list("start_date", flat=True).distinct()
        if project_id:
            return list(queryset.filter(project_id=project_id))
        else:
            return list(queryset)

    if field == "created_by":
        queryset = queryset.values_list("created_by", flat=True).distinct()
        if project_id:
            return list(queryset.filter(project_id=project_id))
        else:
            return list(queryset)

    # Parent groups are the parents that the filtered work items actually reference, so no group names a work item
    # the viewer cannot list
    if field == "parent_id":
        if project_id:
            queryset = queryset.filter(project_id=project_id)
        return [
            *queryset.filter(parent_id__isnull=False).order_by().values_list("parent_id", flat=True).distinct(),
            "None",
        ]

    # Epic groups are the Epics above the filtered work items (an Epic is in its own group), so no group names an
    # Epic the viewer cannot list
    if field == EPIC_GROUP_FIELD:
        if project_id:
            queryset = queryset.filter(project_id=project_id)
        epic_ids = (
            queryset.annotate(epic_id=EpicAncestor())
            .filter(epic_id__isnull=False)
            .order_by()
            .values_list("epic_id", flat=True)
            .distinct()
        )
        return [*epic_ids, "None"]

    return []
