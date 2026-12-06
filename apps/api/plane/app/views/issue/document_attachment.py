# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""
SharePoint files as ordinary work item attachments (B5): where they would go, uploading one (the second half: the
browser has sent the bytes to SharePoint, the API records the document and attaches it), browsing the project's
library, and linking a file that is already there. See ``docs/document-store.md`` and
``plane.utils.document_store.attachments``.

Who may use them: the people who may add attachments to the work item and may use documents, that is admins and
members of the project within the work item edit rule. Guests may add native attachments as before; they have
neither of the two SharePoint actions (documents are not uploaded by guests, and browsing a library is more than they
were given). The library itself is the app's: the picker shows what the project's library settings allow and never
anything outside the library's root folder.
"""

# Python imports
import json

# Django imports
from django.core.serializers.json import DjangoJSONEncoder
from django.db import transaction
from django.utils import timezone

# Third party imports
from rest_framework import status
from rest_framework.response import Response

# Module imports
from .. import BaseAPIView
from plane.app.permissions import ROLE, allow_permission
from plane.bgtasks.issue_activities_task import issue_activity
from plane.db.models import DocumentProvider, Issue, Project
from plane.utils.document_store.attachments import (
    AttachmentLinkError,
    attach_document,
    attachment_target,
    browse_entries,
    clean_relative_path,
    join_relative,
    mime_type_for,
    relative_path_from_url,
)
from plane.utils.document_store.base import DocumentStoreError
from plane.utils.document_store.libraries import folder_web_url, folder_segments
from plane.utils.document_store.service import DocumentRequestError, finish_upload, link_existing_file
from plane.utils.document_store.sharepoint import SharePointStore
from plane.utils.host import base_host
from plane.utils.sharepoint.config import get_sharepoint_max_file_size
from plane.utils.work_item_edit_rule import restrict_work_item_changes

NOT_AVAILABLE = {
    "sharepoint_off": "SharePoint is not set up or is switched off on this instance.",
    "no_library": "No SharePoint library is set as the default of this workspace or chosen by this project.",
    "chosen": "This project keeps its documents in Pi-Plane's own storage.",
}
UNAVAILABLE_FALLBACK = "SharePoint files cannot be attached to work items of this project."


def _error(message, code, http_status=status.HTTP_400_BAD_REQUEST):
    return Response({"error": message, "error_code": code}, status=http_status)


def _store_error(error):
    return _error(error.message, error.code, error.http_status)


def _library_data(library):
    return {
        "id": str(library.id),
        "name": library.name,
        "web_url": library.web_url,
        "folder_web_url": folder_web_url(library.web_url, folder_segments(library.root_path)),
        "has_address": bool(library.web_url),
    }


def _work_item(slug, project_id, issue_id):
    """(project, issue) of the URL, or (None, None) when the work item is not in this workspace and project."""
    project = Project.objects.filter(workspace__slug=slug, pk=project_id).first()
    issue = Issue.issue_objects.filter(workspace__slug=slug, project_id=project_id, pk=issue_id).first()
    return (project, issue) if project is not None and issue is not None else (None, None)


def _target(project):
    """(target, error response): where SharePoint attachments of the project go, or why they cannot."""
    target = attachment_target(project)
    if target.available:
        return target, None
    return None, _error(NOT_AVAILABLE.get(target.reason, UNAVAILABLE_FALLBACK), "sharepoint_unavailable", 409)


def _log_created(request, issue, data):
    issue_activity.delay(
        type="attachment.activity.created",
        requested_data=None,
        actor_id=str(request.user.id),
        issue_id=str(issue.id),
        project_id=str(issue.project_id),
        current_instance=json.dumps(data, cls=DjangoJSONEncoder),
        epoch=int(timezone.now().timestamp()),
        notification=True,
        origin=base_host(request=request, is_app=True),
    )


def _attachment_data(asset, document, version):
    from plane.app.serializers import IssueAttachmentSerializer

    context = {"attached_documents": {str(document.id): (document, version)}}
    return IssueAttachmentSerializer(asset, context=context).data


class IssueDocumentAttachmentTargetEndpoint(BaseAPIView):
    """
    GET: whether "Upload to SharePoint" and "Link existing SharePoint file" are offered for this work item, and where
    the files go: ``{"available", "reason", "message", "library": {...} | null, "max_file_size"}``. Not available
    when SharePoint is not set up or switched off, or no library is the project's, with the reason.
    """

    @allow_permission([ROLE.ADMIN, ROLE.MEMBER])
    def get(self, request, slug, project_id, issue_id):
        project, issue = _work_item(slug, project_id, issue_id)
        if issue is None:
            return _error("Work item not found.", "not_found", status.HTTP_404_NOT_FOUND)
        target = attachment_target(project)
        return Response(
            {
                "available": target.available,
                "reason": target.reason,
                "message": "" if target.available else NOT_AVAILABLE.get(target.reason, UNAVAILABLE_FALLBACK),
                "library": _library_data(target.library) if target.available else None,
                "max_file_size": get_sharepoint_max_file_size() if target.available else None,
            }
        )


class IssueDocumentAttachmentEndpoint(BaseAPIView):
    """
    POST ``{"upload_token", "sha256"}``: the browser has sent the file to SharePoint (the upload began with
    ``documents/uploads/`` and ``{"provider": "sharepoint", "issue_id"}``). Records the document and attaches it to
    the work item; answers the attachment, as the list shows it. Finishing the same upload again answers the same
    attachment.
    """

    @allow_permission([ROLE.ADMIN, ROLE.MEMBER])
    @restrict_work_item_changes(param="issue_id")
    def post(self, request, slug, project_id, issue_id):
        project, issue = _work_item(slug, project_id, issue_id)
        if issue is None:
            return _error("Work item not found.", "not_found", status.HTTP_404_NOT_FOUND)
        data = request.data if isinstance(request.data, dict) else {}
        try:
            version = finish_upload(
                project=project,
                user=request.user,
                token=data.get("upload_token"),
                sha256=data.get("sha256"),
                request=request,
            )
        except (DocumentRequestError, DocumentStoreError) as error:
            return _store_error(error)
        document = version.document
        if document.provider != DocumentProvider.SHAREPOINT or str(document.issue_id) != str(issue.id):
            # An upload of something else (another work item, or Pi-Plane's own storage): not an attachment here
            return _error(
                "This upload is not a SharePoint file of this work item.",
                "invalid_upload_token",
                status.HTTP_400_BAD_REQUEST,
            )
        asset, created = attach_document(issue=issue, document=document, version=version, user=request.user)
        payload = _attachment_data(asset, document, version)
        if created:
            _log_created(request, issue, payload)
        return Response(payload, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)


class IssueDocumentAttachmentBrowseEndpoint(BaseAPIView):
    """
    GET ``?path=``: the folders and files in a folder of the project's library, ``path`` from the library's root
    folder ("" is the root). Nothing outside the root folder is ever listed: the path is cleaned part by part and
    Graph is asked for exactly that folder of the library's drive.
    """

    @allow_permission([ROLE.ADMIN, ROLE.MEMBER])
    def get(self, request, slug, project_id, issue_id):
        project, issue = _work_item(slug, project_id, issue_id)
        if issue is None:
            return _error("Work item not found.", "not_found", status.HTTP_404_NOT_FOUND)
        target, error = _target(project)
        if error:
            return error
        try:
            relative = clean_relative_path(request.query_params.get("path"))
            entries = browse_entries(SharePointStore(library=target.library), relative)
        except AttachmentLinkError as failure:
            return _error(failure.message, failure.code, failure.http_status)
        except DocumentStoreError as failure:
            return _store_error(failure)
        return Response({"path": join_relative(relative), "library": _library_data(target.library), "entries": entries})


class IssueDocumentAttachmentLinkEndpoint(BaseAPIView):
    """
    POST ``{"path"}`` (from the library's root folder, as browsing gives it) or ``{"url"}`` (a pasted SharePoint
    address): attach a file that is already in the project's library, without copying it. Answers the attachment, as
    the list shows it. A file already attached to this work item is refused with ``already_attached``.
    """

    @allow_permission([ROLE.ADMIN, ROLE.MEMBER])
    @restrict_work_item_changes(param="issue_id")
    def post(self, request, slug, project_id, issue_id):
        project, issue = _work_item(slug, project_id, issue_id)
        if issue is None:
            return _error("Work item not found.", "not_found", status.HTTP_404_NOT_FOUND)
        target, error = _target(project)
        if error:
            return error
        library = target.library
        data = request.data if isinstance(request.data, dict) else {}
        try:
            if data.get("url"):
                relative = relative_path_from_url(library, data.get("url"))
            else:
                relative = clean_relative_path(data.get("path"))
            if not relative:
                raise AttachmentLinkError("Pick a file.", code="invalid_path")
            store = SharePointStore(library=library)
            stored = store.file_at_path(join_relative(relative))
        except AttachmentLinkError as failure:
            return _error(failure.message, failure.code, failure.http_status)
        except DocumentStoreError as failure:
            if failure.code == "file_missing":
                return _error("There is no such file in the library.", "file_missing", status.HTTP_404_NOT_FOUND)
            return _store_error(failure)

        mime_type = mime_type_for(stored.name)
        if not mime_type:
            return _error("This type of file cannot be attached.", "invalid_type")
        if stored.size <= 0:
            return _error("The file is empty.", "invalid_size")
        if stored.size > store.max_file_size():
            return _error("The file is larger than SharePoint documents may be on this instance.", "file_too_large")

        with transaction.atomic():
            # The lock link_existing_file takes on an existing document holds until the row is made
            document, version = link_existing_file(
                project=project, issue=issue, user=request.user, library=library, stored=stored, mime_type=mime_type
            )
            asset, created = attach_document(issue=issue, document=document, version=version, user=request.user)
        if not created:
            return _error(
                "This file is already attached to this work item.", "already_attached", status.HTTP_409_CONFLICT
            )
        payload = _attachment_data(asset, document, version)
        _log_created(request, issue, payload)
        return Response(payload, status=status.HTTP_201_CREATED)


__all__ = [
    "IssueDocumentAttachmentBrowseEndpoint",
    "IssueDocumentAttachmentEndpoint",
    "IssueDocumentAttachmentLinkEndpoint",
    "IssueDocumentAttachmentTargetEndpoint",
]
