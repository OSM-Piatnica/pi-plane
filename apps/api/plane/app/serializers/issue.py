# Copyright (c) 2023-present Plane Software, Inc. and contributors
# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# Modified by Okręgowa Spółdzielnia Mleczarska w Piątnicy in 2026.
# See the LICENSE file for details.

# Django imports
from django.utils import timezone
from django.core.validators import URLValidator
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

# Third Party imports
from rest_framework import serializers
from plane.utils.content_validator import validate_reaction_value

# Module imports
from .base import BaseSerializer, DynamicBaseSerializer
from .asset import validate_uploaded_file
from .user import UserLiteSerializer
from .state import StateLiteSerializer
from .project import ProjectLiteSerializer
from .workspace import WorkspaceLiteSerializer
from plane.bgtasks.group_assignment_notification_task import queue_group_assignment_notifications
from plane.db.models import (
    User,
    Issue,
    IssueActivity,
    IssueComment,
    ProjectUserProperty,
    IssueAssignee,
    IssueGroupAssignee,
    UserGroup,
    IssueSubscriber,
    IssueLabel,
    Label,
    CycleIssue,
    Cycle,
    Module,
    ModuleIssue,
    IssueLink,
    FileAsset,
    IssueReaction,
    CommentReaction,
    IssueVote,
    IssueRelation,
    State,
    IssueVersion,
    IssueDescriptionVersion,
    Project,
    ProjectMember,
    EstimatePoint,
    IssueType,
)
from plane.utils.content_validator import (
    validate_html_content,
    validate_binary_data,
)
from plane.utils.project_groups import ASSIGNABLE_GROUP_MESSAGE, GroupNotInProjectError, assignable_group_ids
from plane.utils.project_weekend_days import get_project_weekend_days
from plane.utils.project_issue_types import issue_type_assignment_error, raise_issue_type_assignment_error
from plane.utils.approval.hooks import (
    after_work_item_created,
    refuse_review_creation,
    refuse_system_managed_state,
)
from plane.utils.milestone_dates import apply_milestone_dates
from plane.utils.work_item_dates import apply_date_rules
from plane.utils.work_item_hierarchy import WorkItemInvariantError, validate_work_item_parent


class IssueFlatSerializer(BaseSerializer):
    ## Contain only flat fields

    class Meta:
        model = Issue
        fields = [
            "id",
            "name",
            "description_json",
            "description_html",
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
            "sort_order",
            "is_draft",
        ]


class IssueProjectLiteSerializer(BaseSerializer):
    project_detail = ProjectLiteSerializer(source="project", read_only=True)

    class Meta:
        model = Issue
        fields = ["id", "project_detail", "name", "sequence_id"]
        read_only_fields = fields


##TODO: Find a better way to write this serializer
## Find a better approach to save manytomany?
class IssueCreateSerializer(BaseSerializer):
    # ids
    type_id = serializers.PrimaryKeyRelatedField(
        source="type", queryset=IssueType.objects.all(), required=False, allow_null=True
    )
    state_id = serializers.PrimaryKeyRelatedField(
        source="state", queryset=State.all_state_objects.all(), required=False, allow_null=True
    )
    parent_id = serializers.PrimaryKeyRelatedField(
        source="parent", queryset=Issue.objects.all(), required=False, allow_null=True
    )
    label_ids = serializers.ListField(
        child=serializers.PrimaryKeyRelatedField(queryset=Label.objects.all()),
        write_only=True,
        required=False,
    )
    assignee_ids = serializers.ListField(
        child=serializers.PrimaryKeyRelatedField(queryset=User.objects.all()),
        write_only=True,
        required=False,
    )
    # Write-only: the interactive client asks for the one-time "first finish/due fills both" default.
    initialize_paired_date = serializers.BooleanField(write_only=True, required=False)
    paired_date_defaulted = serializers.ChoiceField(
        choices=["finish_date", "target_date"], write_only=True, required=False
    )
    group_assignee_ids = serializers.ListField(child=serializers.UUIDField(), write_only=True, required=False)
    # The workflow of a new acceptance, with the approvers chosen from a template's groups (see
    # utils/approval/template_workflow.py); only a new work item of kind approval takes it
    approval_workflow = serializers.ListField(child=serializers.DictField(), write_only=True, required=False)
    project_id = serializers.UUIDField(source="project.id", read_only=True)
    workspace_id = serializers.UUIDField(source="workspace.id", read_only=True)

    class Meta:
        model = Issue
        fields = "__all__"
        read_only_fields = [
            "dates_initialized",
            "finish_date_origin",
            "target_date_origin",
            "due_date_at_completion",
            "workspace",
            "project",
            "created_by",
            "updated_by",
            "created_at",
            "updated_at",
            "completed_at",
            "deleted_at",
            "archived_at",
            "sequence_id",
            # Written only through state_id and parent_id: the raw fields would override those aliases
            # (e.g. {"state": null} undoing the triage state the intake view forces)
            "state",
            "parent",
        ]

    def get_fields(self):
        fields = super().get_fields()
        # is_draft is set when a work item is created, not changed afterwards.
        if self.instance is not None:
            fields["is_draft"].read_only = True
        return fields

    def to_representation(self, instance):
        data = super().to_representation(instance)
        assignee_ids = self.initial_data.get("assignee_ids")
        data["assignee_ids"] = assignee_ids if assignee_ids else []
        label_ids = self.initial_data.get("label_ids")
        data["label_ids"] = label_ids if label_ids else []
        data["type_id"] = instance.type_id
        return data

    def validate(self, attrs):
        allow_triage = self.context.get("allow_triage_state", False)
        state_manager = State.triage_objects if allow_triage else State.objects

        # A milestone is one day: its start follows its finish (or the other way round); the due date stays apart
        apply_milestone_dates(
            self.instance, attrs, attrs["type"] if "type" in attrs else getattr(self.instance, "type", None)
        )
        # One shared rule for start/finish/due: duration (in the project's working days), the finish >= start
        # invariant and the one-time "first finish or due fills both" default. Due is never compared with start.
        self.date_notices = apply_date_rules(
            self.instance,
            attrs,
            get_project_weekend_days(self.context.get("project_id") or getattr(self.instance, "project_id", None)),
        )

        # Validate description content for security
        if "description_html" in attrs and attrs["description_html"]:
            is_valid, error_msg, sanitized_html = validate_html_content(attrs["description_html"])
            if not is_valid:
                raise serializers.ValidationError({"error": "html content is not valid"})
            # Update the attrs with sanitized HTML if available
            if sanitized_html is not None:
                attrs["description_html"] = sanitized_html

        if "description_binary" in attrs and attrs["description_binary"]:
            is_valid, error_msg = validate_binary_data(attrs["description_binary"])
            if not is_valid:
                raise serializers.ValidationError({"description_binary": "Invalid binary data"})

        # Validate assignees are from project
        if attrs.get("assignee_ids", []):
            attrs["assignee_ids"] = ProjectMember.objects.filter(
                project_id=self.context["project_id"],
                role__gte=15,
                is_active=True,
                member_id__in=attrs["assignee_ids"],
            ).values_list("member_id", flat=True)

        # Groups the work item is assigned to must be groups of the workspace
        if attrs.get("group_assignee_ids"):
            # The update does not pass the workspace in its context, the project always tells it
            workspace_id = (
                Project.objects.filter(pk=self.context["project_id"]).values_list("workspace_id", flat=True).first()
            )
            attrs["group_assignee_ids"] = list(
                UserGroup.objects.filter(workspace_id=workspace_id, id__in=attrs["group_assignee_ids"]).values_list(
                    "id", flat=True
                )
            )
            # Only the groups added now must be members of the project; the ones already on the work item stay
            # even when their group was taken out of the project later
            already = (
                set(IssueGroupAssignee.objects.filter(issue=self.instance).values_list("group_id", flat=True))
                if self.instance is not None and getattr(self.instance, "pk", None)
                else set()
            )
            added = set(attrs["group_assignee_ids"]) - already
            if added and not added <= assignable_group_ids(self.context["project_id"], workspace_id):
                raise GroupNotInProjectError({"error": ASSIGNABLE_GROUP_MESSAGE})

        # Validate labels are from project
        if attrs.get("label_ids"):
            label_ids = [label.id for label in attrs["label_ids"]]
            attrs["label_ids"] = list(
                Label.objects.filter(
                    project_id=self.context.get("project_id"),
                    id__in=label_ids,
                ).values_list("id", flat=True)
            )

        # Check state is from the project only else raise validation error
        if (
            attrs.get("state")
            and not state_manager.filter(
                project_id=self.context.get("project_id"),
                pk=attrs.get("state").id,
            ).exists()
        ):
            raise serializers.ValidationError("State is not valid please pass a valid state_id")

        # Acceptance (C1): the engine owns the state of approval and review work items, and only the workflow of
        # an acceptance makes review items
        refuse_system_managed_state(getattr(self, "instance", None), attrs.get("state"))
        if getattr(self, "instance", None) is None and "type" in attrs:
            refuse_review_creation(attrs.get("type"))
        self._creation_workflow = None
        if attrs.get("approval_workflow") is not None:
            self._creation_workflow = self._check_approval_workflow(attrs.pop("approval_workflow"), attrs.get("type"))

        from crum import get_current_user
        from plane.utils.workflow import (
            is_work_item_creation_allowed,
            request_approval,
            validate_state_transition,
        )

        request = self.context.get("request")
        user = request.user if request and hasattr(request, "user") else get_current_user()
        new_state = attrs.get("state")
        instance = getattr(self, "instance", None)

        if user and not user.is_anonymous and new_state:
            if instance:
                if instance.state_id != new_state.id:
                    result = validate_state_transition(instance, instance.state_id, new_state.id, user.id)
                    if not result.allowed:
                        if result.needs_approval and result.flow:
                            request_approval(instance, result.flow, user.id)
                            attrs.pop("state", None)
                        else:
                            raise serializers.ValidationError({"state_id": result.error_message})
            else:
                issue_type = attrs.get("type")
                issue_type_id = issue_type.id if issue_type else None
                if not is_work_item_creation_allowed(self.context.get("project_id"), str(new_state.id), issue_type_id):
                    raise serializers.ValidationError(
                        {"state_id": "New work items cannot be created in this state according to the workflow."}
                    )

        # A finished work item reopened under a completed parent takes the parent with it, once confirmed
        self._reopen_parents_from = None
        if instance and attrs.get("state") and attrs["state"].id != instance.state_id:
            from plane.utils.parent_completion_rule import (
                ParentReopenRequired,
                is_reopen_confirmed,
                reopen_confirmation_payload,
            )

            payload = reopen_confirmation_payload(instance, attrs["state"].id, is_reopen_confirmed(self.initial_data))
            if payload:
                raise ParentReopenRequired(payload)
            self._reopen_parents_from = instance.state_id

        # Check parent issue is from workspace as it can be cross workspace
        if (
            attrs.get("parent")
            and not Issue.objects.filter(
                project_id=self.context.get("project_id"),
                pk=attrs.get("parent").id,
            ).exists()
        ):
            raise serializers.ValidationError("Parent is not valid issue_id please pass a valid issue_id")

        if (
            attrs.get("estimate_point")
            and not EstimatePoint.objects.filter(
                project_id=self.context.get("project_id"),
                pk=attrs.get("estimate_point").id,
            ).exists()
        ):
            raise serializers.ValidationError("Estimate point is not valid please pass a valid estimate_point_id")

        issue_type = attrs.get("type")
        project_id = self.context.get("project_id")
        # Checked whenever a type was sent, null included: clearing the type is a change of type as well
        if "type" in attrs and project_id:
            type_error = issue_type_assignment_error(
                project_id, issue_type, getattr(self.instance, "type", None), existing=self.instance is not None
            )
            if type_error:
                raise_issue_type_assignment_error(type_error)

        # Parent rules (same project, no cycle, an Epic has no parent) hold for the type and parent the work
        # item ends up with, so a type change alone is checked against the parent it already has.
        if project_id and ("parent" in attrs or "type" in attrs):
            effective_parent = attrs["parent"] if "parent" in attrs else getattr(self.instance, "parent", None)
            effective_type = attrs["type"] if "type" in attrs else getattr(self.instance, "type", None)
            try:
                validate_work_item_parent(
                    project_id=project_id,
                    workspace_id=Project.objects.filter(pk=project_id).values_list("workspace_id", flat=True).first(),
                    issue_type=effective_type,
                    parent=effective_parent,
                    issue_id=getattr(self.instance, "pk", None),
                )
            except WorkItemInvariantError as error:
                raise serializers.ValidationError({error.field: error.message})

        self._reschedule_plan = None
        self.relation_warnings = []
        # Checked last on purpose: the dates are the ones `apply_date_rules` derived
        # above, and a state the workflow just pulled out of attrs no longer counts as a change.
        if self.instance is not None:
            from plane.utils.issue_timeline_relation_validation import RelationWarnings, validate_issue_update_payload

            from plane.utils.issue_reschedule import RescheduleOffered, decide_for_issue_update

            # rules broken only through an estimated finish (date mode `start_known`) are saved with a warning
            warnings = RelationWarnings()
            timeline_error = validate_issue_update_payload(self.instance, attrs, warnings)
            self.relation_warnings = warnings.payload()
            # Dates that only come too early for what depends on this work item can be fixed by moving those
            # along, and sub-work items can follow their parent, once the person agrees
            decision = decide_for_issue_update(
                self.instance, attrs, request.user if request else None, timeline_error, self.initial_data
            )
            if decision.refusal:
                raise serializers.ValidationError(decision.refusal)
            if decision.offer:
                raise RescheduleOffered(decision.offer)
            self._reschedule_plan = decision.plan

        return attrs

    def _check_approval_workflow(self, entries, issue_type):
        """The chosen workflow of a new acceptance, as the request of the workflow, or a 400."""
        from django.utils import timezone

        from plane.utils.approval.service import ApprovalRequestError
        from plane.utils.approval.template_workflow import validate_creation_workflow

        if getattr(self, "instance", None) is not None or issue_type is None or issue_type.kind != "approval":
            raise serializers.ValidationError({"approval_workflow": "Only a new acceptance takes a workflow."})
        try:
            return validate_creation_workflow(
                workspace_id=self.context["workspace_id"],
                project_id=self.context["project_id"],
                entries=entries,
                today=timezone.localdate(),
            )
        except ApprovalRequestError as error:
            raise serializers.ValidationError({"approval_workflow": error.message, "error_code": error.code})

    def create(self, validated_data):
        assignees = validated_data.pop("assignee_ids", None)
        group_assignees = validated_data.pop("group_assignee_ids", None)
        labels = validated_data.pop("label_ids", None)

        project_id = self.context["project_id"]
        workspace_id = self.context["workspace_id"]
        default_assignee_id = self.context["default_assignee_id"]

        # Create Issue
        issue = Issue.objects.create(**validated_data, project_id=project_id)

        # Issue Audit Users
        created_by_id = issue.created_by_id
        updated_by_id = issue.updated_by_id

        if assignees is not None and len(assignees):
            try:
                IssueAssignee.objects.bulk_create(
                    [
                        IssueAssignee(
                            assignee_id=assignee_id,
                            issue=issue,
                            project_id=project_id,
                            workspace_id=workspace_id,
                            created_by_id=created_by_id,
                            updated_by_id=updated_by_id,
                        )
                        for assignee_id in assignees
                    ],
                    batch_size=10,
                )
            except IntegrityError:
                pass
        else:
            # Then assign it to default assignee, if it is a valid assignee
            if (
                default_assignee_id is not None
                and ProjectMember.objects.filter(
                    member_id=default_assignee_id,
                    project_id=project_id,
                    role__gte=15,
                    is_active=True,
                ).exists()
            ):
                try:
                    IssueAssignee.objects.create(
                        assignee_id=default_assignee_id,
                        issue=issue,
                        project_id=project_id,
                        workspace_id=workspace_id,
                        created_by_id=created_by_id,
                        updated_by_id=updated_by_id,
                    )
                except IntegrityError:
                    pass

        if group_assignees:
            IssueGroupAssignee.objects.bulk_create(
                [
                    IssueGroupAssignee(
                        group_id=group_id,
                        issue=issue,
                        project_id=project_id,
                        workspace_id=workspace_id,
                        created_by_id=created_by_id,
                        updated_by_id=updated_by_id,
                    )
                    for group_id in group_assignees
                ],
                batch_size=10,
                ignore_conflicts=True,
            )
            queue_group_assignment_notifications(issue.id, [], group_assignees, created_by_id)

        if labels is not None and len(labels):
            try:
                IssueLabel.objects.bulk_create(
                    [
                        IssueLabel(
                            label_id=label_id,
                            issue=issue,
                            project_id=project_id,
                            workspace_id=workspace_id,
                            created_by_id=created_by_id,
                            updated_by_id=updated_by_id,
                        )
                        for label_id in labels
                    ],
                    batch_size=10,
                )
            except IntegrityError:
                pass

        # A new work item of kind approval gets its acceptance with one step (C1)
        request = self.context.get("request")
        actor = getattr(request, "user", None) if request else None
        after_work_item_created(issue, actor)
        if getattr(self, "_creation_workflow", None):
            from plane.utils.approval.template_workflow import apply_creation_workflow

            apply_creation_workflow(issue, self._creation_workflow, actor)

        return issue

    def update(self, instance, validated_data):
        assignees = validated_data.pop("assignee_ids", None)
        group_assignees = validated_data.pop("group_assignee_ids", None)
        labels = validated_data.pop("label_ids", None)

        # Related models
        project_id = instance.project_id
        workspace_id = instance.workspace_id
        created_by_id = instance.created_by_id
        updated_by_id = instance.updated_by_id

        if group_assignees is not None:
            previous_group_ids = set(
                IssueGroupAssignee.objects.filter(issue=instance).values_list("group_id", flat=True)
            )
            IssueGroupAssignee.objects.filter(issue=instance).delete()
            IssueGroupAssignee.objects.bulk_create(
                [
                    IssueGroupAssignee(
                        group_id=group_id,
                        issue=instance,
                        project_id=project_id,
                        workspace_id=workspace_id,
                        created_by_id=created_by_id,
                        updated_by_id=updated_by_id,
                    )
                    for group_id in group_assignees
                ],
                batch_size=10,
                ignore_conflicts=True,
            )
            queue_group_assignment_notifications(instance.id, previous_group_ids, group_assignees)

        if assignees is not None:
            IssueAssignee.objects.filter(issue=instance).delete()
            try:
                IssueAssignee.objects.bulk_create(
                    [
                        IssueAssignee(
                            assignee_id=assignee_id,
                            issue=instance,
                            project_id=project_id,
                            workspace_id=workspace_id,
                            created_by_id=created_by_id,
                            updated_by_id=updated_by_id,
                        )
                        for assignee_id in assignees
                    ],
                    batch_size=10,
                    ignore_conflicts=True,
                )
            except IntegrityError:
                pass

        if labels is not None:
            IssueLabel.objects.filter(issue=instance).delete()
            try:
                IssueLabel.objects.bulk_create(
                    [
                        IssueLabel(
                            label_id=label_id,
                            issue=instance,
                            project_id=project_id,
                            workspace_id=workspace_id,
                            created_by_id=created_by_id,
                            updated_by_id=updated_by_id,
                        )
                        for label_id in labels
                    ],
                    batch_size=10,
                    ignore_conflicts=True,
                )
            except IntegrityError:
                pass

        # Time updation occues even when other related models are updated
        instance.updated_at = timezone.now()
        previous_state_id = getattr(self, "_reopen_parents_from", None)
        reschedule_plan = getattr(self, "_reschedule_plan", None)
        with transaction.atomic():
            instance = super().update(instance, validated_data)
            if previous_state_id:
                from plane.utils.parent_completion_rule import reopen_parents

                reopen_parents(instance, previous_state_id, instance.updated_by_id)
            if reschedule_plan:
                from plane.utils.issue_reschedule import apply_shifts

                apply_shifts(reschedule_plan, instance.updated_by_id)
        return instance


class IssueActivitySerializer(BaseSerializer):
    actor_detail = UserLiteSerializer(read_only=True, source="actor")
    issue_detail = IssueFlatSerializer(read_only=True, source="issue")
    project_detail = ProjectLiteSerializer(read_only=True, source="project")
    workspace_detail = WorkspaceLiteSerializer(read_only=True, source="workspace")
    source_data = serializers.SerializerMethodField()
    shift_cause = serializers.SerializerMethodField()

    def get_shift_cause(self, obj):
        """The work item whose change moved this one along, for a date entry written by a shift of dependents.

        Its reference is read now, not when the entry was written, so the link survives a changed identifier. One
        query per distinct cause in a list of entries.
        """
        if obj.field not in ("start_date", "finish_date") or not obj.old_identifier:
            return None
        causes = self.root.__dict__.setdefault("_shift_causes", {})
        cause_id = str(obj.old_identifier)
        if cause_id not in causes:
            cause = (
                Issue.objects.filter(pk=cause_id, workspace_id=obj.workspace_id)
                .values("id", "project_id", "sequence_id", "project__identifier")
                .first()
            )
            causes[cause_id] = cause and {
                "id": str(cause["id"]),
                "project_id": str(cause["project_id"]),
                "sequence_id": cause["sequence_id"],
                "project_identifier": cause["project__identifier"],
            }
        return causes[cause_id]

    def get_source_data(self, obj):
        if hasattr(obj, "issue") and hasattr(obj.issue, "source_data") and obj.issue.source_data:
            return {
                "source": obj.issue.source_data[0].source,
                "source_email": obj.issue.source_data[0].source_email,
                "extra": obj.issue.source_data[0].extra,
            }
        return None

    class Meta:
        model = IssueActivity
        fields = "__all__"


class ProjectUserPropertySerializer(BaseSerializer):
    class Meta:
        model = ProjectUserProperty
        fields = "__all__"
        read_only_fields = ["user", "workspace", "project"]


class LabelSerializer(BaseSerializer):
    class Meta:
        model = Label
        fields = [
            "parent",
            "name",
            "color",
            "id",
            "project_id",
            "workspace_id",
            "sort_order",
        ]
        read_only_fields = ["workspace", "project"]

    def validate_name(self, value):
        project_id = self.context.get("project_id")

        label = Label.objects.filter(project_id=project_id, name__iexact=value)

        if self.instance:
            label = label.exclude(id=self.instance.pk)

        if label.exists():
            raise serializers.ValidationError(detail="LABEL_NAME_ALREADY_EXISTS")

        return value

    def validate_parent(self, value):
        # PUT passes no project in the context, so an update takes it from the label itself
        project_id = self.instance.project_id if self.instance else self.context["project_id"]
        if value and value.project_id != project_id:
            raise serializers.ValidationError(detail="LABEL_PARENT_NOT_IN_PROJECT")

        return value


class LabelLiteSerializer(BaseSerializer):
    class Meta:
        model = Label
        fields = ["id", "name", "color"]


class IssueLabelSerializer(BaseSerializer):
    class Meta:
        model = IssueLabel
        fields = "__all__"
        read_only_fields = ["workspace", "project"]


class IssueRelationSerializer(BaseSerializer):
    id = serializers.UUIDField(source="related_issue.id", read_only=True)
    project_id = serializers.PrimaryKeyRelatedField(source="related_issue.project_id", read_only=True)
    sequence_id = serializers.IntegerField(source="related_issue.sequence_id", read_only=True)
    name = serializers.CharField(source="related_issue.name", read_only=True)
    relation_type = serializers.CharField(read_only=True)
    state_id = serializers.UUIDField(source="related_issue.state.id", read_only=True)
    priority = serializers.CharField(source="related_issue.priority", read_only=True)
    assignee_ids = serializers.ListField(
        child=serializers.PrimaryKeyRelatedField(queryset=User.objects.all()),
        write_only=True,
        required=False,
    )

    class Meta:
        model = IssueRelation
        fields = [
            "id",
            "project_id",
            "sequence_id",
            "relation_type",
            "name",
            "state_id",
            "priority",
            "assignee_ids",
            "created_by",
            "created_at",
            "updated_at",
            "updated_by",
        ]
        read_only_fields = [
            "workspace",
            "project",
            "created_by",
            "created_at",
            "updated_by",
            "updated_at",
        ]


class RelatedIssueSerializer(BaseSerializer):
    id = serializers.UUIDField(source="issue.id", read_only=True)
    project_id = serializers.PrimaryKeyRelatedField(source="issue.project_id", read_only=True)
    sequence_id = serializers.IntegerField(source="issue.sequence_id", read_only=True)
    name = serializers.CharField(source="issue.name", read_only=True)
    relation_type = serializers.CharField(read_only=True)
    state_id = serializers.UUIDField(source="issue.state.id", read_only=True)
    priority = serializers.CharField(source="issue.priority", read_only=True)
    assignee_ids = serializers.ListField(
        child=serializers.PrimaryKeyRelatedField(queryset=User.objects.all()),
        write_only=True,
        required=False,
    )

    class Meta:
        model = IssueRelation
        fields = [
            "id",
            "project_id",
            "sequence_id",
            "relation_type",
            "name",
            "state_id",
            "priority",
            "assignee_ids",
            "created_by",
            "created_at",
            "updated_by",
            "updated_at",
        ]
        read_only_fields = [
            "workspace",
            "project",
            "created_by",
            "created_at",
            "updated_by",
            "updated_at",
        ]


class IssueAssigneeSerializer(BaseSerializer):
    assignee_details = UserLiteSerializer(read_only=True, source="assignee")

    class Meta:
        model = IssueAssignee
        fields = "__all__"


class CycleBaseSerializer(BaseSerializer):
    class Meta:
        model = Cycle
        fields = "__all__"
        read_only_fields = [
            "workspace",
            "project",
            "created_by",
            "updated_by",
            "created_at",
            "updated_at",
        ]


class IssueCycleDetailSerializer(BaseSerializer):
    cycle_detail = CycleBaseSerializer(read_only=True, source="cycle")

    class Meta:
        model = CycleIssue
        fields = "__all__"
        read_only_fields = [
            "workspace",
            "project",
            "created_by",
            "updated_by",
            "created_at",
            "updated_at",
        ]


class ModuleBaseSerializer(BaseSerializer):
    class Meta:
        model = Module
        fields = "__all__"
        read_only_fields = [
            "workspace",
            "project",
            "created_by",
            "updated_by",
            "created_at",
            "updated_at",
        ]


class IssueModuleDetailSerializer(BaseSerializer):
    module_detail = ModuleBaseSerializer(read_only=True, source="module")

    class Meta:
        model = ModuleIssue
        fields = "__all__"
        read_only_fields = [
            "workspace",
            "project",
            "created_by",
            "updated_by",
            "created_at",
            "updated_at",
        ]


class IssueLinkSerializer(BaseSerializer):
    created_by_detail = UserLiteSerializer(read_only=True, source="created_by")

    class Meta:
        model = IssueLink
        fields = "__all__"
        read_only_fields = [
            "workspace",
            "project",
            "created_by",
            "updated_by",
            "created_at",
            "updated_at",
            "issue",
        ]

    def to_internal_value(self, data):
        # Modify the URL before validation by appending http:// if missing
        url = data.get("url", "")
        if url and not url.startswith(("http://", "https://")):
            data["url"] = "http://" + url

        return super().to_internal_value(data)

    def validate_url(self, value):
        # Use Django's built-in URLValidator for validation
        url_validator = URLValidator()
        try:
            url_validator(value)
        except ValidationError:
            raise serializers.ValidationError({"error": "Invalid URL format."})

        return value

    # Validation if url already exists
    def create(self, validated_data):
        if IssueLink.objects.filter(url=validated_data.get("url"), issue_id=validated_data.get("issue_id")).exists():
            raise serializers.ValidationError({"error": "URL already exists for this Issue"})
        return IssueLink.objects.create(**validated_data)

    def update(self, instance, validated_data):
        if (
            IssueLink.objects.filter(url=validated_data.get("url"), issue_id=instance.issue_id)
            .exclude(pk=instance.id)
            .exists()
        ):
            raise serializers.ValidationError({"error": "URL already exists for this Issue"})

        return super().update(instance, validated_data)


class IssueLinkLiteSerializer(BaseSerializer):
    class Meta:
        model = IssueLink
        fields = [
            "id",
            "issue_id",
            "title",
            "url",
            "metadata",
            "created_by_id",
            "created_at",
        ]
        read_only_fields = fields


class IssueAttachmentSerializer(BaseSerializer):
    """
    A work item attachment. ``source`` says where the file is kept: ``native`` (Pi-Plane's own storage) or
    ``sharepoint`` (a document of the store attached to the work item, B5). A SharePoint attachment also names its
    document and version, the address of the file in SharePoint and the checksum status of that version. The view
    passes ``attached_documents`` (``plane.utils.document_store.attachments``) for a list, so a list takes two queries.
    """

    asset_url = serializers.CharField(read_only=True)
    source = serializers.SerializerMethodField()
    document_id = serializers.SerializerMethodField()
    document_version = serializers.SerializerMethodField()
    web_url = serializers.SerializerMethodField()
    checksum_status = serializers.SerializerMethodField()

    class Meta:
        model = FileAsset
        fields = "__all__"
        read_only_fields = [
            "created_by",
            "updated_by",
            "created_at",
            "updated_at",
            "workspace",
            "project",
            "issue",
        ]

    def validate_asset(self, value):
        return validate_uploaded_file(value)

    def _document(self, asset):
        from plane.utils.document_store.attachments import attachment_document

        return attachment_document(asset, self.context.get("attached_documents"))

    def get_source(self, asset):
        from plane.utils.document_store.attachments import is_document_attachment

        if not is_document_attachment(asset):
            return "native"
        document, _ = self._document(asset)
        return document.provider if document is not None else "sharepoint"

    def get_document_id(self, asset):
        document, _ = self._document(asset)
        return str(document.id) if document is not None else None

    def get_document_version(self, asset):
        _, version = self._document(asset)
        return version.number if version is not None else None

    def get_web_url(self, asset):
        document, _ = self._document(asset)
        return document.web_url if document is not None else ""

    def get_checksum_status(self, asset):
        _, version = self._document(asset)
        return version.checksum_status if version is not None else None

    def to_representation(self, asset):
        data = super().to_representation(asset)
        document, version = self._document(asset)
        if document is not None:
            # The file as it is now: its latest version and the name it was given in the store
            data["attributes"] = {
                **(data.get("attributes") or {}),
                "name": document.name,
                "type": document.mime_type,
                "size": version.size if version is not None else 0,
            }
        return data


class IssueAttachmentLiteSerializer(DynamicBaseSerializer):
    class Meta:
        model = FileAsset
        fields = [
            "id",
            "asset",
            "attributes",
            # "issue_id",
            "created_by",
            "updated_at",
            "updated_by",
            "asset_url",
        ]
        read_only_fields = fields


class IssueReactionSerializer(BaseSerializer):
    actor_detail = UserLiteSerializer(read_only=True, source="actor")

    class Meta:
        model = IssueReaction
        fields = "__all__"
        read_only_fields = ["workspace", "project", "issue", "actor", "deleted_at"]

    def validate_reaction(self, value):
        return validate_reaction_value(value)


class IssueReactionLiteSerializer(DynamicBaseSerializer):
    display_name = serializers.CharField(source="actor.display_name", read_only=True)

    class Meta:
        model = IssueReaction
        fields = ["id", "actor", "issue", "reaction", "display_name"]


class CommentReactionSerializer(BaseSerializer):
    display_name = serializers.CharField(source="actor.display_name", read_only=True)

    class Meta:
        model = CommentReaction
        fields = [
            "id",
            "actor",
            "comment",
            "reaction",
            "display_name",
            "deleted_at",
            "workspace",
            "project",
            "created_at",
            "updated_at",
            "created_by",
            "updated_by",
        ]
        read_only_fields = ["workspace", "project", "comment", "actor", "deleted_at", "created_by", "updated_by"]

    def validate_reaction(self, value):
        return validate_reaction_value(value)


class IssueVoteSerializer(BaseSerializer):
    actor_detail = UserLiteSerializer(read_only=True, source="actor")

    class Meta:
        model = IssueVote
        fields = ["issue", "vote", "workspace", "project", "actor", "actor_detail"]
        read_only_fields = fields


class IssueCommentSerializer(BaseSerializer):
    actor_detail = UserLiteSerializer(read_only=True, source="actor")
    issue_detail = IssueFlatSerializer(read_only=True, source="issue")
    project_detail = ProjectLiteSerializer(read_only=True, source="project")
    workspace_detail = WorkspaceLiteSerializer(read_only=True, source="workspace")
    comment_reactions = CommentReactionSerializer(read_only=True, many=True)
    is_member = serializers.BooleanField(read_only=True)

    class Meta:
        model = IssueComment
        fields = "__all__"
        read_only_fields = [
            "workspace",
            "project",
            "issue",
            "created_by",
            "updated_by",
            "created_at",
            "updated_at",
        ]

    def validate(self, attrs):
        if "comment_html" in attrs and attrs["comment_html"]:
            is_valid, error_msg, sanitized_html = validate_html_content(attrs["comment_html"])
            if not is_valid:
                raise serializers.ValidationError({"comment_html": "HTML content is not valid"})
            if sanitized_html is not None:
                attrs["comment_html"] = sanitized_html
        return attrs


class IssueStateFlatSerializer(BaseSerializer):
    state_detail = StateLiteSerializer(read_only=True, source="state")
    project_detail = ProjectLiteSerializer(read_only=True, source="project")

    class Meta:
        model = Issue
        fields = ["id", "sequence_id", "name", "state_detail", "project_detail"]


# Issue Serializer with state details
class IssueStateSerializer(DynamicBaseSerializer):
    label_details = LabelLiteSerializer(read_only=True, source="labels", many=True)
    state_detail = StateLiteSerializer(read_only=True, source="state")
    project_detail = ProjectLiteSerializer(read_only=True, source="project")
    assignee_details = UserLiteSerializer(read_only=True, source="assignees", many=True)
    sub_issues_count = serializers.IntegerField(read_only=True)
    attachment_count = serializers.IntegerField(read_only=True)
    link_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Issue
        fields = "__all__"


class IssueIntakeSerializer(DynamicBaseSerializer):
    label_ids = serializers.ListField(child=serializers.UUIDField(), required=False)

    class Meta:
        model = Issue
        fields = [
            "id",
            "name",
            "priority",
            "sequence_id",
            "project_id",
            "created_at",
            "label_ids",
            "created_by",
        ]
        read_only_fields = fields


class IssueSerializer(DynamicBaseSerializer):
    # ids
    type_id = serializers.UUIDField(read_only=True, allow_null=True)
    cycle_id = serializers.PrimaryKeyRelatedField(read_only=True)
    module_ids = serializers.ListField(child=serializers.UUIDField(), required=False)

    # Many to many
    label_ids = serializers.ListField(child=serializers.UUIDField(), required=False)
    assignee_ids = serializers.ListField(child=serializers.UUIDField(), required=False)
    # The groups the work item is assigned to; left out of answers of views that do not annotate it
    group_assignee_ids = serializers.ListField(child=serializers.UUIDField(), required=False)
    # The roles of departments on the work item ({"group_id", "role"}); empty where the project has RACI off
    raci = serializers.ListField(child=serializers.DictField(), required=False)

    # Count items
    sub_issues_count = serializers.IntegerField(read_only=True)
    attachment_count = serializers.IntegerField(read_only=True)
    link_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Issue
        fields = [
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
            "module_ids",
            "label_ids",
            "assignee_ids",
            "group_assignee_ids",
            "raci",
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
        ]
        read_only_fields = fields

    def validate(self, data):
        if (
            data.get("state_id")
            and not State.objects.filter(project_id=self.context.get("project_id"), pk=data.get("state_id")).exists()
        ):
            raise serializers.ValidationError("State is not valid please pass a valid state_id")

        from crum import get_current_user
        from plane.utils.workflow import request_approval, validate_state_transition

        request = self.context.get("request")
        user = request.user if request and hasattr(request, "user") else get_current_user()
        new_state_id = data.get("state_id")
        instance = getattr(self, "instance", None)

        if user and not user.is_anonymous and new_state_id and instance and instance.state_id != new_state_id:
            result = validate_state_transition(instance, instance.state_id, new_state_id, user.id)
            if not result.allowed:
                if result.needs_approval and result.flow:
                    request_approval(instance, result.flow, user.id)
                    data.pop("state_id", None)
                else:
                    raise serializers.ValidationError({"state_id": result.error_message})

        return data


class IssueListDetailSerializer(serializers.Serializer):
    def __init__(self, *args, **kwargs):
        # Extract expand parameter and store it as instance variable
        self.expand = kwargs.pop("expand", []) or []
        # Extract fields parameter and store it as instance variable
        self.fields = kwargs.pop("fields", []) or []
        super().__init__(*args, **kwargs)

    def get_module_ids(self, obj):
        return [module.module_id for module in obj.issue_module.all()]

    def get_label_ids(self, obj):
        return [label.label_id for label in obj.label_issue.all()]

    def get_assignee_ids(self, obj):
        return [assignee.assignee_id for assignee in obj.issue_assignee.all()]

    def to_representation(self, instance):
        data = {
            # Basic fields
            "id": instance.id,
            "name": instance.name,
            "state_id": instance.state_id,
            "sort_order": instance.sort_order,
            "completed_at": instance.completed_at,
            "estimate_point": instance.estimate_point_id,
            "priority": instance.priority,
            "start_date": instance.start_date,
            "target_date": instance.target_date,
            "finish_date": instance.finish_date,
            "dates_initialized": instance.dates_initialized,
            "due_date_at_completion": instance.due_date_at_completion,
            "date_mode": instance.date_mode,
            "is_external_wait": instance.is_external_wait,
            "duration": instance.duration,
            "sequence_id": instance.sequence_id,
            "project_id": instance.project_id,
            "parent_id": instance.parent_id,
            "created_at": instance.created_at,
            "updated_at": instance.updated_at,
            "created_by": instance.created_by_id,
            "updated_by": instance.updated_by_id,
            "is_draft": instance.is_draft,
            "archived_at": instance.archived_at,
            "type_id": instance.type_id,
            # Computed fields
            "cycle_id": instance.cycle_id,
            "module_ids": self.get_module_ids(instance),
            "label_ids": self.get_label_ids(instance),
            "assignee_ids": self.get_assignee_ids(instance),
            "group_assignee_ids": getattr(instance, "group_assignee_ids", []),
            "raci": getattr(instance, "raci", []),
            "sub_issues_count": instance.sub_issues_count,
            "attachment_count": instance.attachment_count,
            "link_count": instance.link_count,
        }

        # Handle expanded fields only when requested - using direct field access
        if self.expand:
            if "issue_relation" in self.expand:
                relations = []
                for relation in instance.issue_relation.all():
                    related_issue = relation.related_issue
                    # If the related issue is deleted, skip it
                    if not related_issue:
                        continue
                    # Add the related issue to the relations list
                    relations.append(
                        {
                            "id": related_issue.id,
                            "project_id": related_issue.project_id,
                            "sequence_id": related_issue.sequence_id,
                            "name": related_issue.name,
                            "relation_type": relation.relation_type,
                            "lag_days": relation.lag_days,
                            "state_id": related_issue.state_id,
                            "priority": related_issue.priority,
                            "created_by": related_issue.created_by_id,
                            "created_at": related_issue.created_at,
                            "updated_at": related_issue.updated_at,
                            "updated_by": related_issue.updated_by_id,
                        }
                    )
                data["issue_relation"] = relations

            if "issue_related" in self.expand:
                related = []
                for relation in instance.issue_related.all():
                    issue = relation.issue
                    # If the related issue is deleted, skip it
                    if not issue:
                        continue
                    # Add the related issue to the related list
                    related.append(
                        {
                            "id": issue.id,
                            "project_id": issue.project_id,
                            "sequence_id": issue.sequence_id,
                            "name": issue.name,
                            "relation_type": relation.relation_type,
                            "lag_days": relation.lag_days,
                            "state_id": issue.state_id,
                            "priority": issue.priority,
                            "created_by": issue.created_by_id,
                            "created_at": issue.created_at,
                            "updated_at": issue.updated_at,
                            "updated_by": issue.updated_by_id,
                        }
                    )
                data["issue_related"] = related

        return data


class IssueLiteSerializer(DynamicBaseSerializer):
    class Meta:
        model = Issue
        fields = ["id", "sequence_id", "project_id"]
        read_only_fields = fields


class IssueDetailSerializer(IssueSerializer):
    description_html = serializers.CharField()
    is_subscribed = serializers.BooleanField(read_only=True)
    is_intake = serializers.BooleanField(read_only=True)

    class Meta(IssueSerializer.Meta):
        fields = IssueSerializer.Meta.fields + [
            "description_html",
            "is_subscribed",
            "is_intake",
        ]
        read_only_fields = fields


class IssuePublicSerializer(BaseSerializer):
    project_detail = ProjectLiteSerializer(read_only=True, source="project")
    state_detail = StateLiteSerializer(read_only=True, source="state")
    reactions = IssueReactionSerializer(read_only=True, many=True, source="issue_reactions")
    votes = IssueVoteSerializer(read_only=True, many=True)

    class Meta:
        model = Issue
        fields = [
            "id",
            "name",
            "description_html",
            "sequence_id",
            "state",
            "state_detail",
            "project",
            "project_detail",
            "workspace",
            "priority",
            "target_date",
            "finish_date",
            "dates_initialized",
            "due_date_at_completion",
            "date_mode",
            "is_external_wait",
            "reactions",
            "votes",
        ]
        read_only_fields = fields


class IssueSubscriberSerializer(BaseSerializer):
    class Meta:
        model = IssueSubscriber
        fields = "__all__"
        read_only_fields = ["workspace", "project", "issue"]


class IssueVersionDetailSerializer(BaseSerializer):
    class Meta:
        model = IssueVersion
        fields = [
            "id",
            "workspace",
            "project",
            "issue",
            "parent",
            "state",
            "estimate_point",
            "name",
            "priority",
            "start_date",
            "target_date",
            "finish_date",
            "dates_initialized",
            "due_date_at_completion",
            "date_mode",
            "is_external_wait",
            "duration",
            "assignees",
            "sequence_id",
            "labels",
            "sort_order",
            "completed_at",
            "archived_at",
            "is_draft",
            "external_source",
            "external_id",
            "type",
            "cycle",
            "modules",
            "meta",
            "name",
            "last_saved_at",
            "owned_by",
            "created_at",
            "updated_at",
            "created_by",
            "updated_by",
        ]
        read_only_fields = ["workspace", "project", "issue"]


class IssueDescriptionVersionDetailSerializer(BaseSerializer):
    class Meta:
        model = IssueDescriptionVersion
        fields = [
            "id",
            "workspace",
            "project",
            "issue",
            "description_binary",
            "description_html",
            "description_stripped",
            "description_json",
            "last_saved_at",
            "owned_by",
            "created_at",
            "updated_at",
            "created_by",
            "updated_by",
        ]
        read_only_fields = ["workspace", "project", "issue"]
