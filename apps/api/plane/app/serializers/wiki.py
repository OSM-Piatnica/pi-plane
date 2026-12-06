# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from rest_framework import serializers

from plane.db.models import Page
from plane.utils.content_validator import validate_html_content

MAX_NAME_LENGTH = 255


class WikiPageWriteSerializer(serializers.Serializer):
    """What a request may set on a workspace page. The description goes through its own endpoint (live editing), the
    lock and archive state through theirs; the owner, the workspace and ``is_global`` are never taken from a request."""

    name = serializers.CharField(max_length=MAX_NAME_LENGTH, required=False, allow_blank=True)
    parent = serializers.UUIDField(required=False, allow_null=True)
    access = serializers.ChoiceField(choices=[Page.PUBLIC_ACCESS, Page.PRIVATE_ACCESS], required=False)
    color = serializers.CharField(max_length=255, required=False, allow_blank=True)
    logo_props = serializers.JSONField(required=False)
    view_props = serializers.JSONField(required=False)
    sort_order = serializers.FloatField(required=False, min_value=0, max_value=1.0e9)
    description_html = serializers.CharField(required=False, allow_blank=True)

    def validate_logo_props(self, value):
        return value if isinstance(value, dict) else self._reject("logo_props must be an object.")

    def validate_view_props(self, value):
        return value if isinstance(value, dict) else self._reject("view_props must be an object.")

    def validate_description_html(self, value):
        is_valid, error_message, sanitized = validate_html_content(value)
        if not is_valid:
            raise serializers.ValidationError(error_message)
        return sanitized if sanitized is not None else value

    @staticmethod
    def _reject(message):
        raise serializers.ValidationError(message)


class WikiPageSerializer(serializers.ModelSerializer):
    """A workspace page as the wiki lists and shows it. Same field names as the project page serializers, so the
    web page store reads both."""

    is_favorite = serializers.SerializerMethodField()
    label_ids = serializers.SerializerMethodField()
    project_ids = serializers.SerializerMethodField()

    class Meta:
        model = Page
        fields = [
            "id",
            "name",
            "owned_by",
            "access",
            "color",
            "parent",
            "sort_order",
            "is_favorite",
            "is_locked",
            "archived_at",
            "workspace",
            "created_at",
            "updated_at",
            "created_by",
            "updated_by",
            "view_props",
            "logo_props",
            "label_ids",
            "project_ids",
        ]
        read_only_fields = fields

    def get_is_favorite(self, obj):
        # favorites use the project page machinery, which needs a project: not offered for workspace pages
        return False

    def get_label_ids(self, obj):
        return []

    def get_project_ids(self, obj):
        return []


class WikiPageDetailSerializer(WikiPageSerializer):
    description_html = serializers.CharField(read_only=True)

    class Meta(WikiPageSerializer.Meta):
        fields = WikiPageSerializer.Meta.fields + ["description_html"]
        read_only_fields = fields
