# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# Modified by Okręgowa Spółdzielnia Mleczarska w Piątnicy in 2026.
# See the LICENSE file for details.

# Python imports
import json
import uuid

# Django imports
from django.db import transaction
from django.utils import timezone
from django.core.serializers.json import DjangoJSONEncoder
from django.conf import settings
from django.http import HttpResponseRedirect

# Third Party imports
from rest_framework.response import Response
from rest_framework import status
from rest_framework.parsers import MultiPartParser, FormParser

# Module imports
from .. import BaseAPIView
from plane.utils.work_item_edit_rule import restrict_work_item_changes
from ..asset.v2 import can_modify_asset
from plane.app.serializers import IssueAttachmentSerializer
from plane.db.models import FileAsset, Issue, Workspace
from plane.bgtasks.issue_activities_task import issue_activity
from plane.app.permissions import allow_permission, issue_hidden_from_guest, ROLE
from plane.settings.storage import get_storage
from plane.throttles.asset import AssetUserRateThrottle
from plane.utils.path_validator import sanitize_filename
from plane.bgtasks.storage_metadata_task import get_asset_object_metadata
from plane.utils.host import base_host
from plane.utils.file_size_limit import get_file_size_limit
from plane.utils.document_store.attachments import attached_documents, is_document_attachment


def attachments_data(assets):
    """The attachments serialized as one list: native files and SharePoint documents (B5), documents in two queries."""
    assets = list(assets)
    serializer = IssueAttachmentSerializer(
        assets, many=True, context={"attached_documents": attached_documents(assets)}
    )
    return serializer.data


def document_attachment_redirect(request, slug, project_id, asset):
    """
    The download of a SharePoint attachment: a redirect through the document store to the latest recorded version of
    its document, with the checks of ``DocumentVersionDownloadEndpoint`` (a version whose checksum does not match is
    refused). Nothing here touches Pi-Plane's own bucket.
    """
    from plane.utils.document_store.attachments import attachment_document
    from plane.utils.document_store.base import DocumentStoreError
    from plane.utils.document_store.service import store_for_document
    from plane.db.models import ChecksumStatus

    document, version = attachment_document(asset)
    if document is None or version is None:
        return Response(
            {"error": "The document of this attachment no longer exists.", "error_code": "document_missing"},
            status=status.HTTP_404_NOT_FOUND,
        )
    if version.checksum_status == ChecksumStatus.MISMATCH and request.query_params.get("accept_mismatch") != "true":
        return Response(
            {
                "error": "The stored file of this version does not match what was uploaded.",
                "error_code": "checksum_mismatch",
            },
            status=status.HTTP_409_CONFLICT,
        )
    try:
        url = store_for_document(document, request=request).download_url(document, version)
    except DocumentStoreError as error:
        return Response({"error": error.message, "error_code": error.code}, status=error.http_status)
    return HttpResponseRedirect(url)


class IssueAttachmentEndpoint(BaseAPIView):
    serializer_class = IssueAttachmentSerializer
    model = FileAsset
    parser_classes = (MultiPartParser, FormParser)
    throttle_classes = [AssetUserRateThrottle]

    @allow_permission([ROLE.ADMIN, ROLE.MEMBER, ROLE.GUEST])
    @restrict_work_item_changes(param="issue_id")
    def post(self, request, slug, project_id, issue_id):
        # A restricted guest may only add attachments to issues they created,
        # mirroring the issue-detail visibility rule.
        if issue_hidden_from_guest(request, slug, project_id, issue_id):
            return Response(
                {"error": "You are not allowed to view this issue"},
                status=status.HTTP_403_FORBIDDEN,
            )
        serializer = IssueAttachmentSerializer(data=request.data)
        workspace = Workspace.objects.get(slug=slug)
        # The URL issue must belong to the URL workspace + project (404 otherwise).
        Issue.objects.get(pk=issue_id, workspace=workspace, project_id=project_id)
        if serializer.is_valid():
            # size/is_uploaded are server-derived: the file is stored by this save, so it is complete.
            serializer.save(
                project_id=project_id,
                issue_id=issue_id,
                workspace_id=workspace.id,
                entity_type=FileAsset.EntityTypeContext.ISSUE_ATTACHMENT,
                size=serializer.validated_data["asset"].size,
                is_uploaded=True,
            )
            issue_activity.delay(
                type="attachment.activity.created",
                requested_data=None,
                actor_id=str(self.request.user.id),
                issue_id=str(self.kwargs.get("issue_id", None)),
                project_id=str(self.kwargs.get("project_id", None)),
                current_instance=json.dumps(serializer.data, cls=DjangoJSONEncoder),
                epoch=int(timezone.now().timestamp()),
                notification=True,
                origin=base_host(request=request, is_app=True),
            )
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @allow_permission([ROLE.ADMIN], creator=True, model=FileAsset)
    @restrict_work_item_changes(param="issue_id")
    def delete(self, request, slug, project_id, issue_id, pk):
        issue_attachment = FileAsset.objects.filter(
            pk=pk, workspace__slug=slug, project_id=project_id, issue_id=issue_id
        ).first()
        if not issue_attachment:
            return Response(
                {"error": "Issue attachment not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        issue_attachment.asset.delete(save=False)
        issue_attachment.delete()
        issue_activity.delay(
            type="attachment.activity.deleted",
            requested_data=None,
            actor_id=str(self.request.user.id),
            issue_id=str(self.kwargs.get("issue_id", None)),
            project_id=str(self.kwargs.get("project_id", None)),
            current_instance=None,
            epoch=int(timezone.now().timestamp()),
            notification=True,
            origin=base_host(request=request, is_app=True),
        )

        return Response(status=status.HTTP_204_NO_CONTENT)

    @allow_permission([ROLE.ADMIN, ROLE.MEMBER, ROLE.GUEST])
    def get(self, request, slug, project_id, issue_id):
        # A restricted guest may only see attachments of issues they created,
        # mirroring the issue-detail visibility rule.
        if issue_hidden_from_guest(request, slug, project_id, issue_id):
            return Response(
                {"error": "You are not allowed to view this issue"},
                status=status.HTTP_403_FORBIDDEN,
            )
        issue_attachments = FileAsset.objects.filter(
            issue_id=issue_id,
            entity_type=FileAsset.EntityTypeContext.ISSUE_ATTACHMENT,
            workspace__slug=slug,
            project_id=project_id,
        )
        return Response(attachments_data(issue_attachments), status=status.HTTP_200_OK)


class IssueAttachmentV2Endpoint(BaseAPIView):
    serializer_class = IssueAttachmentSerializer
    model = FileAsset
    throttle_classes = [AssetUserRateThrottle]

    @allow_permission([ROLE.ADMIN, ROLE.MEMBER, ROLE.GUEST])
    @restrict_work_item_changes(param="issue_id")
    def post(self, request, slug, project_id, issue_id):
        # A restricted guest may only add attachments to issues they created,
        # mirroring the issue-detail visibility rule.
        if issue_hidden_from_guest(request, slug, project_id, issue_id):
            return Response(
                {"error": "You are not allowed to view this issue"},
                status=status.HTTP_403_FORBIDDEN,
            )
        name = sanitize_filename(request.data.get("name")) or "unnamed"
        type = request.data.get("type", False)
        size = int(request.data.get("size", get_file_size_limit()))

        if not type or type not in settings.ATTACHMENT_MIME_TYPES:
            return Response(
                {"error": "Invalid file type.", "status": False},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Get the workspace
        workspace = Workspace.objects.get(slug=slug)

        # The URL issue must belong to the URL workspace + project (404 otherwise).
        Issue.objects.get(pk=issue_id, workspace=workspace, project_id=project_id)

        # asset key
        asset_key = f"{workspace.id}/{uuid.uuid4().hex}-{name}"

        # Get the size limit
        size_limit = min(size, get_file_size_limit())

        # Create a File Asset
        asset = FileAsset.objects.create(
            attributes={"name": name, "type": type, "size": size_limit},
            asset=asset_key,
            size=size_limit,
            workspace_id=workspace.id,
            created_by=request.user,
            issue_id=issue_id,
            project_id=project_id,
            entity_type=FileAsset.EntityTypeContext.ISSUE_ATTACHMENT,
        )

        # Get the presigned URL
        storage = get_storage(request=request)

        # Generate a presigned URL to share an S3 object
        presigned_url = storage.generate_presigned_post(object_name=asset_key, file_type=type, file_size=size_limit)

        # Return the presigned URL
        return Response(
            {
                "upload_data": presigned_url,
                "asset_id": str(asset.id),
                "attachment": IssueAttachmentSerializer(asset).data,
                "asset_url": asset.asset_url,
            },
            status=status.HTTP_200_OK,
        )

    @allow_permission([ROLE.ADMIN], creator=True, model=FileAsset)
    @restrict_work_item_changes(param="issue_id")
    def delete(self, request, slug, project_id, issue_id, pk):
        issue_attachment = FileAsset.objects.get(pk=pk, workspace__slug=slug, project_id=project_id, issue_id=issue_id)
        issue_attachment.is_deleted = True
        issue_attachment.deleted_at = timezone.now()
        issue_attachment.save()

        issue_activity.delay(
            type="attachment.activity.deleted",
            requested_data=None,
            actor_id=str(self.request.user.id),
            issue_id=str(issue_id),
            project_id=str(project_id),
            current_instance=None,
            epoch=int(timezone.now().timestamp()),
            notification=True,
            origin=base_host(request=request, is_app=True),
        )

        return Response(status=status.HTTP_204_NO_CONTENT)

    @allow_permission([ROLE.ADMIN, ROLE.MEMBER, ROLE.GUEST])
    def get(self, request, slug, project_id, issue_id, pk=None):
        # A restricted guest may only see attachments of issues they created,
        # mirroring the issue-detail visibility rule.
        if issue_hidden_from_guest(request, slug, project_id, issue_id):
            return Response(
                {"error": "You are not allowed to view this issue"},
                status=status.HTTP_403_FORBIDDEN,
            )
        if pk:
            # Get the asset
            asset = FileAsset.objects.get(id=pk, workspace__slug=slug, project_id=project_id, issue_id=issue_id)

            # A SharePoint file: the document store serves it
            if is_document_attachment(asset):
                return document_attachment_redirect(request, slug, project_id, asset)

            # Check if the asset is uploaded
            if not asset.is_uploaded:
                return Response(
                    {"error": "The asset is not uploaded.", "status": False},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            storage = get_storage(request=request)
            presigned_url = storage.generate_presigned_url(
                object_name=asset.asset.name,
                disposition="attachment",
                filename=asset.attributes.get("name"),
            )
            return HttpResponseRedirect(presigned_url)

        # Get all the attachments
        issue_attachments = FileAsset.objects.filter(
            issue_id=issue_id,
            entity_type=FileAsset.EntityTypeContext.ISSUE_ATTACHMENT,
            workspace__slug=slug,
            project_id=project_id,
            is_uploaded=True,
        )
        # Serialize the attachments: native files and SharePoint documents in one list
        return Response(attachments_data(issue_attachments), status=status.HTTP_200_OK)

    @allow_permission([ROLE.ADMIN, ROLE.MEMBER, ROLE.GUEST])
    @restrict_work_item_changes(param="issue_id")
    def patch(self, request, slug, project_id, issue_id, pk):
        # A restricted guest may only touch attachments of issues they created,
        # mirroring the issue-detail visibility rule.
        if issue_hidden_from_guest(request, slug, project_id, issue_id):
            return Response(
                {"error": "You are not allowed to view this issue"},
                status=status.HTTP_403_FORBIDDEN,
            )
        issue_attachment = FileAsset.objects.get(pk=pk, workspace__slug=slug, project_id=project_id, issue_id=issue_id)
        if is_document_attachment(issue_attachment):
            # Nothing was uploaded to Pi-Plane's storage, so there is nothing to confirm or to read metadata of
            return Response(status=status.HTTP_204_NO_CONTENT)

        # Locked until the confirmation is saved. The cleanup of unconfirmed uploads locks the row too, so it either
        # removed the row before this, which is a 404 here, or finds it confirmed and leaves it with its object.
        with transaction.atomic():
            issue_attachment = FileAsset.objects.select_for_update(of=("self",)).get(
                pk=pk,
                workspace__slug=slug,
                project_id=project_id,
                issue_id=issue_id,
                entity_type=FileAsset.EntityTypeContext.ISSUE_ATTACHMENT,
            )
            # Only its uploader or a project admin may confirm an attachment, as in delete
            if not can_modify_asset(request.user, issue_attachment):
                return Response(
                    {"error": "You don't have the required permissions."},
                    status=status.HTTP_403_FORBIDDEN,
                )
            current_instance = json.dumps(IssueAttachmentSerializer(issue_attachment).data, cls=DjangoJSONEncoder)
            is_first_confirmation = not issue_attachment.is_uploaded
            # created_by stays as set at creation: delete permission is based on it
            issue_attachment.is_uploaded = True
            issue_attachment.save(update_fields=["is_uploaded", "updated_by", "updated_at"])

        # Queued only once the confirmation is saved, and only for the first one
        if is_first_confirmation:
            issue_activity.delay(
                type="attachment.activity.created",
                requested_data=None,
                actor_id=str(self.request.user.id),
                issue_id=str(self.kwargs.get("issue_id", None)),
                project_id=str(self.kwargs.get("project_id", None)),
                current_instance=current_instance,
                epoch=int(timezone.now().timestamp()),
                notification=True,
                origin=base_host(request=request, is_app=True),
            )

        # Get the storage metadata
        if not issue_attachment.storage_metadata:
            get_asset_object_metadata.delay(str(issue_attachment.id))
        return Response(status=status.HTTP_204_NO_CONTENT)
