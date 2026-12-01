# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""
Remarks on a document version: list, add (a remark or a reply), change the text, resolve, reopen and remove. See
``docs/annotations.md``.

Who may do what: everyone who may see the document reads its remarks and adds remarks and replies, guests included
(reviewers can be guests; decision 3 of the roadmap). Only the author changes the text. Admins and members resolve
and reopen any remark, guests only their own. The author or a project admin removes one. Only the latest version of
a document takes changes; older versions are read-only, and so is every version of a document other than a PDF.
"""

# Python imports
import json

# Django imports
from django.core.serializers.json import DjangoJSONEncoder
from django.utils import timezone

# Third party imports
from rest_framework import status
from rest_framework.response import Response

# Module imports
from .. import BaseAPIView
from .base import _document, _error, _version
from plane.app.permissions import ROLE, allow_permission
from plane.app.serializers.document import DocumentAnnotationSerializer
from plane.bgtasks.issue_activities_task import issue_activity
from plane.db.models import DocumentAnnotation, ProjectMember, WorkspaceMember
from plane.utils.document_annotations import (
    AnnotationError,
    create_annotation,
    delete_annotation,
    edit_annotation,
    set_resolved,
)
from plane.utils.host import base_host

READ_ROLES = [ROLE.ADMIN, ROLE.MEMBER, ROLE.GUEST]


def _annotation_error(error: AnnotationError):
    return _error(error.message, error.code, error.http_status)


def _project_role(request, slug, project_id) -> int | None:
    """The caller's role in the project; a workspace admin who is in the project counts as a project admin."""
    role = (
        ProjectMember.objects.filter(workspace__slug=slug, project_id=project_id, member=request.user, is_active=True)
        .values_list("role", flat=True)
        .first()
    )
    if role is not None and role < ROLE.ADMIN.value:
        is_workspace_admin = WorkspaceMember.objects.filter(
            workspace__slug=slug, member=request.user, role=ROLE.ADMIN.value, is_active=True
        ).exists()
        if is_workspace_admin:
            return ROLE.ADMIN.value
    return role


def _version_of(request, slug, project_id, document_id, number):
    """(document, version, error response)."""
    document, error = _document(request, slug, project_id, document_id)
    if error:
        return None, None, error
    version = _version(document, number)
    if version is None:
        return None, None, _error("Version not found.", "not_found", status.HTTP_404_NOT_FOUND)
    return document, version, None


def _record(request, document, version, annotation, action):
    """Writes the change to the activity of the document's work item, if it has one. No notifications (C5)."""
    if not document.issue_id:
        return
    issue_activity.delay(
        type="annotation.activity.changed",
        requested_data=json.dumps(
            {
                "action": action,
                "annotation_id": str(annotation.id),
                "document": document.name,
                "version": version.number,
                "page": annotation.page,
            },
            cls=DjangoJSONEncoder,
        ),
        current_instance=None,
        actor_id=str(request.user.id),
        issue_id=str(document.issue_id),
        project_id=str(document.project_id),
        epoch=int(timezone.now().timestamp()),
        notification=False,
        origin=base_host(request=request, is_app=True),
    )


class DocumentAnnotationEndpoint(BaseAPIView):
    """
    GET lists the remarks and replies of a version, by page and then oldest first. POST adds a remark
    (``{"kind": "page" | "pin" | "rect", "page", "x"?, "y"?, "w"?, "h"?, "body"}``, coordinates relative to the page)
    or a reply (``{"parent", "body"}``). PATCH ``{"body"}`` changes the text (author only). DELETE removes a remark
    with its replies, or a reply (author or project admin).
    """

    @allow_permission(READ_ROLES)
    def get(self, request, slug, project_id, document_id, number):
        _, version, error = _version_of(request, slug, project_id, document_id, number)
        if error:
            return error
        annotations = DocumentAnnotation.objects.filter(document_version=version).select_related("author")
        return Response(DocumentAnnotationSerializer(annotations, many=True).data)

    @allow_permission(READ_ROLES)
    def post(self, request, slug, project_id, document_id, number):
        document, version, error = _version_of(request, slug, project_id, document_id, number)
        if error:
            return error
        data = request.data if isinstance(request.data, dict) else {}
        try:
            annotation = create_annotation(version=version, user=request.user, data=data)
        except AnnotationError as exc:
            return _annotation_error(exc)
        _record(request, document, version, annotation, "replied" if annotation.parent_id else "created")
        return Response(DocumentAnnotationSerializer(annotation).data, status=status.HTTP_201_CREATED)

    @allow_permission(READ_ROLES)
    def patch(self, request, slug, project_id, document_id, number, annotation_id):
        document, version, error = _version_of(request, slug, project_id, document_id, number)
        if error:
            return error
        annotation = DocumentAnnotation.objects.filter(document_version=version, pk=annotation_id).first()
        if annotation is None:
            return _error("Remark not found.", "not_found", status.HTTP_404_NOT_FOUND)
        data = request.data if isinstance(request.data, dict) else {}
        try:
            edit_annotation(annotation, user=request.user, data=data)
        except AnnotationError as exc:
            return _annotation_error(exc)
        _record(request, document, version, annotation, "edited")
        return Response(DocumentAnnotationSerializer(annotation).data)

    @allow_permission(READ_ROLES)
    def delete(self, request, slug, project_id, document_id, number, annotation_id):
        document, version, error = _version_of(request, slug, project_id, document_id, number)
        if error:
            return error
        annotation = DocumentAnnotation.objects.filter(document_version=version, pk=annotation_id).first()
        if annotation is None:
            return _error("Remark not found.", "not_found", status.HTTP_404_NOT_FOUND)
        is_admin = _project_role(request, slug, project_id) == ROLE.ADMIN.value
        try:
            delete_annotation(annotation, user=request.user, is_project_admin=is_admin)
        except AnnotationError as exc:
            return _annotation_error(exc)
        _record(request, document, version, annotation, "deleted")
        return Response(status=status.HTTP_204_NO_CONTENT)


class DocumentAnnotationResolveEndpoint(BaseAPIView):
    """POST resolves a remark (``resolve/``) or reopens it (``reopen/``). Guests resolve only their own remarks."""

    resolved = True

    @allow_permission(READ_ROLES)
    def post(self, request, slug, project_id, document_id, number, annotation_id):
        document, version, error = _version_of(request, slug, project_id, document_id, number)
        if error:
            return error
        annotation = DocumentAnnotation.objects.filter(document_version=version, pk=annotation_id).first()
        if annotation is None:
            return _error("Remark not found.", "not_found", status.HTTP_404_NOT_FOUND)
        role = _project_role(request, slug, project_id)
        try:
            changed = set_resolved(
                annotation,
                user=request.user,
                resolved=self.resolved,
                may_resolve_others=role is not None and role > ROLE.GUEST.value,
            )
        except AnnotationError as exc:
            return _annotation_error(exc)
        if changed:
            _record(request, document, version, annotation, "resolved" if self.resolved else "reopened")
        return Response(DocumentAnnotationSerializer(annotation).data)


__all__ = ["DocumentAnnotationEndpoint", "DocumentAnnotationResolveEndpoint"]
