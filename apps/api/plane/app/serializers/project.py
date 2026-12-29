# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# Modified by Okręgowa Spółdzielnia Mleczarska w Piątnicy in 2026.
# See the LICENSE file for details.

# Third party imports
from rest_framework import serializers

# Python imports
import re

# Module imports
from .base import BaseSerializer, DynamicBaseSerializer
from django.db.models import Max
from plane.app.serializers.workspace import WorkspaceLiteSerializer
from plane.app.serializers.user import UserLiteSerializer, UserAdminLiteSerializer
from plane.db.models import (
    FileAsset,
    Project,
    ProjectMember,
    ProjectAccessRequest,
    ProjectMemberInvite,
    ProjectIdentifier,
    DeployBoard,
    ProjectPublicMember,
    IssueSequence,
    WorkspaceMember,
)
from plane.utils.content_validator import (
    validate_html_content,
)
from plane.utils.procedure_references import (
    NO_DEFAULT_TYPE_CODE,
    NO_DEFAULT_TYPE_MESSAGE,
    can_enable as can_enable_procedure_references,
    clean_procedure_url,
    clean_procedure_version,
    ensure_procedure_reference_properties,
)
from plane.utils.serializers import validate_auto_close_state


class ProjectSerializer(BaseSerializer):
    workspace_detail = WorkspaceLiteSerializer(source="workspace", read_only=True)
    inbox_view = serializers.BooleanField(read_only=True, source="intake_view")

    class Meta:
        model = Project
        fields = "__all__"
        # Audit fields are set server-side by BaseModel.save(); archived_at is set by the archive route.
        read_only_fields = ["workspace", "archived_at", "deleted_at", "created_by", "updated_by"]

    def validate_estimate(self, value):
        # Only this project's own estimate (or null) can be linked
        if value is not None and (self.instance is None or value.project_id != self.instance.id):
            raise serializers.ValidationError("Invalid estimate.")
        return value

    def validate_default_state(self, value):
        # Only this project's own state (or null) can be linked
        if value is not None and (self.instance is None or value.project_id != self.instance.id):
            raise serializers.ValidationError("Invalid state.")
        return value

    def validate_name(self, name):
        project_id = self.instance.id if self.instance else None
        workspace_id = self.context["workspace_id"]

        if re.match(Project.FORBIDDEN_NAME_CHARS_PATTERN, name):
            raise serializers.ValidationError(detail="PROJECT_NAME_CANNOT_CONTAIN_SPECIAL_CHARACTERS")

        project = Project.objects.filter(name=name, workspace_id=workspace_id)

        if project_id:
            project = project.exclude(id=project_id)

        if project.exists():
            raise serializers.ValidationError(
                detail="PROJECT_NAME_ALREADY_EXIST",
            )

        return name

    def validate_cover_image_asset(self, value):
        # Only this project's own cover asset (or null) can be linked
        if value is not None and (
            self.instance is None
            or value.project_id != self.instance.id
            or value.entity_type != FileAsset.EntityTypeContext.PROJECT_COVER
        ):
            raise serializers.ValidationError("Invalid asset.")
        return value

    def validate_identifier(self, identifier):
        project_id = self.instance.id if self.instance else None
        workspace_id = self.context["workspace_id"]

        if re.match(Project.FORBIDDEN_IDENTIFIER_CHARS_PATTERN, identifier):
            raise serializers.ValidationError(detail="PROJECT_IDENTIFIER_CANNOT_CONTAIN_SPECIAL_CHARACTERS")

        project = Project.objects.filter(identifier=identifier, workspace_id=workspace_id)

        if project_id:
            project = project.exclude(id=project_id)

        if project.exists():
            raise serializers.ValidationError(
                detail="PROJECT_IDENTIFIER_ALREADY_EXIST",
            )

        return identifier

    def validate_procedure_url(self, value):
        try:
            return clean_procedure_url(value)
        except ValueError as exc:
            raise serializers.ValidationError(str(exc))

    def validate_procedure_version(self, value):
        return clean_procedure_version(value)

    def _turns_on_procedure_references(self, data) -> bool:
        return data.get("is_procedure_reference_enabled") is True and not (
            self.instance and self.instance.is_procedure_reference_enabled
        )

    def validate(self, data):
        # Procedure references put their properties on the default type, so a project needs one to turn them on
        if self._turns_on_procedure_references(data):
            project = self.instance
            types_enabled = data.get("is_issue_type_enabled", project.is_issue_type_enabled if project else False)
            if not (project and types_enabled and can_enable_procedure_references(project)):
                raise serializers.ValidationError(
                    {"is_procedure_reference_enabled": NO_DEFAULT_TYPE_MESSAGE, "error_code": NO_DEFAULT_TYPE_CODE}
                )

        # project_lead / default_assignee must be active members of the workspace
        for field in ("project_lead", "default_assignee"):
            user = data.get(field)
            # an unchanged assignment may be resent after the user left the workspace
            if user is not None and self.instance and getattr(self.instance, f"{field}_id") == user.pk:
                continue
            if (
                user is not None
                and not WorkspaceMember.objects.filter(
                    workspace_id=self.context["workspace_id"], member=user, is_active=True
                ).exists()
            ):
                raise serializers.ValidationError({field: "The provided user is not a member of this workspace."})

        validate_auto_close_state(self.instance, data)

        # Validate description content for security
        if "description_html" in data and data["description_html"]:
            is_valid, error_msg, sanitized_html = validate_html_content(str(data["description_html"]))
            # Update the data with sanitized HTML if available
            if sanitized_html is not None:
                data["description_html"] = sanitized_html

            if not is_valid:
                raise serializers.ValidationError({"error": "html content is not valid"})

        return data

    def create(self, validated_data):
        workspace_id = self.context["workspace_id"]

        project = Project.objects.create(**validated_data, workspace_id=workspace_id)

        ProjectIdentifier.objects.create(name=project.identifier, project=project, workspace_id=workspace_id)

        return project

    def update(self, instance, validated_data):
        turning_on = self._turns_on_procedure_references(validated_data)
        project = super().update(instance, validated_data)
        if turning_on:
            # The titles are stored in the language of the person who turns the feature on
            # (plane.utils.procedure_references)
            ensure_procedure_reference_properties(
                project, language=self.context.get("language"), created_by_id=self.context.get("user_id")
            )
        return project


class ProjectLiteSerializer(BaseSerializer):
    class Meta:
        model = Project
        fields = [
            "id",
            "identifier",
            "name",
            "cover_image",
            "cover_image_url",
            "logo_props",
            "description",
        ]
        read_only_fields = fields


class ProjectListSerializer(DynamicBaseSerializer):
    is_favorite = serializers.BooleanField(read_only=True)
    sort_order = serializers.FloatField(read_only=True)
    member_role = serializers.IntegerField(read_only=True)
    anchor = serializers.CharField(read_only=True)
    members = serializers.SerializerMethodField()
    cover_image_url = serializers.CharField(read_only=True)
    inbox_view = serializers.BooleanField(read_only=True, source="intake_view")
    next_work_item_sequence = serializers.SerializerMethodField()
    # whether the signed-in user has an open request to join this (Private) project
    has_pending_access_request = serializers.SerializerMethodField()

    def get_has_pending_access_request(self, obj):
        return bool(getattr(obj, "has_pending_access_request", False))

    def get_members(self, obj):
        project_members = getattr(obj, "members_list", None)
        if project_members is not None:
            # Filter members by the project ID
            return [member.member_id for member in project_members if member.is_active and not member.member.is_bot]
        return []

    def get_next_work_item_sequence(self, obj):
        """Get the next sequence ID that will be assigned to a new issue"""
        max_sequence = IssueSequence.objects.filter(project_id=obj.id).aggregate(max_seq=Max("sequence"))["max_seq"]
        return (max_sequence + 1) if max_sequence else 1

    class Meta:
        model = Project
        fields = "__all__"


class ProjectDetailSerializer(BaseSerializer):
    # workspace = WorkSpaceSerializer(read_only=True)
    default_assignee = UserLiteSerializer(read_only=True)
    project_lead = UserLiteSerializer(read_only=True)
    is_favorite = serializers.BooleanField(read_only=True)
    sort_order = serializers.FloatField(read_only=True)
    member_role = serializers.IntegerField(read_only=True)
    anchor = serializers.CharField(read_only=True)

    class Meta:
        model = Project
        fields = "__all__"


class ProjectMemberSerializer(BaseSerializer):
    workspace = WorkspaceLiteSerializer(read_only=True)
    project = ProjectLiteSerializer(read_only=True)
    member = UserLiteSerializer(read_only=True)

    class Meta:
        model = ProjectMember
        fields = "__all__"
        read_only_fields = ["deleted_at", "created_by", "updated_by", "via_group", "group_role", "direct_role"]


class ProjectMemberPreferenceSerializer(BaseSerializer):
    class Meta:
        model = ProjectMember
        fields = ["preferences", "project_id", "member_id", "workspace_id"]

    def validate_preferences(self, value):
        preferences = self.instance.preferences

        preferences.update(value)
        return preferences


class ProjectMemberAdminSerializer(BaseSerializer):
    workspace = WorkspaceLiteSerializer(read_only=True)
    project = ProjectLiteSerializer(read_only=True)
    member = UserAdminLiteSerializer(read_only=True)

    class Meta:
        model = ProjectMember
        fields = "__all__"
        read_only_fields = ["via_group", "group_role", "direct_role"]


class ProjectMemberRoleSerializer(DynamicBaseSerializer):
    original_role = serializers.IntegerField(source="role", read_only=True)

    class Meta:
        model = ProjectMember
        fields = (
            "id",
            "role",
            "member",
            "project",
            "original_role",
            "created_at",
            "via_group",
            "group_role",
            "direct_role",
        )
        read_only_fields = ["original_role", "created_at", "via_group", "group_role", "direct_role"]


class ProjectMemberInviteSerializer(BaseSerializer):
    project = ProjectLiteSerializer(read_only=True)
    workspace = WorkspaceLiteSerializer(read_only=True)

    class Meta:
        model = ProjectMemberInvite
        fields = "__all__"


class ProjectAccessRequestSerializer(BaseSerializer):
    """An access request to a Private project, with the person asking."""

    requester_detail = UserLiteSerializer(read_only=True, source="requester")

    class Meta:
        model = ProjectAccessRequest
        fields = ["id", "project", "requester", "requester_detail", "status", "message", "decided_at", "created_at"]
        read_only_fields = fields


class ProjectMemberInvitePublicSerializer(BaseSerializer):
    """Safe read-only serializer for the public project invite GET endpoint.

    Intentionally excludes ``email`` and ``token`` so that an unauthenticated
    caller cannot retrieve the invitee's email address or the acceptance token
    (GHSA-2r58-hgv7-635q).
    """

    project = ProjectLiteSerializer(read_only=True)
    workspace = WorkspaceLiteSerializer(read_only=True)

    class Meta:
        model = ProjectMemberInvite
        fields = [
            "id",
            "project",
            "workspace",
            "role",
            "message",
            "accepted",
            "responded_at",
        ]
        read_only_fields = fields


class ProjectIdentifierSerializer(BaseSerializer):
    class Meta:
        model = ProjectIdentifier
        fields = "__all__"


class ProjectMemberLiteSerializer(BaseSerializer):
    member = UserLiteSerializer(read_only=True)
    is_subscribed = serializers.BooleanField(read_only=True)

    class Meta:
        model = ProjectMember
        fields = ["member", "id", "is_subscribed"]
        read_only_fields = fields


class DeployBoardSerializer(BaseSerializer):
    project_details = ProjectLiteSerializer(read_only=True, source="project")
    workspace_detail = WorkspaceLiteSerializer(read_only=True, source="workspace")

    class Meta:
        model = DeployBoard
        fields = "__all__"
        # The published entity is fixed when the board is created from the URL project.
        read_only_fields = ["workspace", "project", "anchor", "entity_identifier", "entity_name"]

    def validate_intake(self, intake):
        # A board can only publish an intake from its own project.
        if intake and intake.project_id != getattr(self.instance, "project_id", None):
            raise serializers.ValidationError("Intake is not valid please pass a valid intake")
        return intake


class ProjectPublicMemberSerializer(BaseSerializer):
    class Meta:
        model = ProjectPublicMember
        fields = "__all__"
        read_only_fields = ["workspace", "project", "member"]
