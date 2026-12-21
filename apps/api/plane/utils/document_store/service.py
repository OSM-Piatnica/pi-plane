# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""
Documents and versions in the database, on top of a store.

An upload has two steps. ``begin_upload`` asks the store for a place and returns, next to the target for the
browser, a signed upload token that holds everything the second step needs (nothing is written to the database
yet, so an abandoned upload leaves no row behind). ``finish_upload`` checks the token, asks the store whether the
bytes arrived, and records the version (and, for the first version, the document) under a lock on the document, so
numbers are consecutive. Finishing the same upload again returns the same version.

The SHA-256 the browser computed is stored with the version, and ``verify_document_version_checksum`` (a Celery
task) reads the stored bytes and compares.
"""

import re
from dataclasses import dataclass
from uuid import uuid4

from django.conf import settings
from django.core import signing
from django.db import IntegrityError, transaction
from django.db.models import Max
from django.utils import timezone

from plane.db.models import DocumentAnnotation, FileAsset
from plane.db.models.document import (
    DOCUMENT_ATTACHMENT_SOURCE,
    ChecksumStatus,
    Document,
    DocumentLibrary,
    DocumentProvider,
    DocumentVersion,
    DocumentVersionSource,
)

from .base import DocumentStoreError, UploadRequest, changed_since
from .native import NativeStore
from .libraries import project_target
from .sharepoint import SharePointStore

UPLOAD_TOKEN_SALT = "plane.documents.upload"
# How long the browser has between beginning and finishing an upload. Longer than a presigned POST lives (one hour
# by default), because a large file in a SharePoint upload session can take longer.
UPLOAD_TOKEN_MAX_AGE = 24 * 3600
_SHA256_RE = re.compile(r"[0-9a-f]{64}")
MAX_NAME_LENGTH = 255


class DocumentRequestError(Exception):
    """A request about documents that cannot be done as asked; the message is safe to show."""

    def __init__(self, message: str, *, code: str, http_status: int = 400):
        super().__init__(message)
        self.message = message
        self.code = code
        self.http_status = http_status


# ---------------------------------------------------------------------- choosing the store


def store_for_new_document(project, *, request=None):
    """
    (store, library, target) for a new document of `project`: SharePoint when it is switched on for the instance and
    the project has a library (its own choice, or the workspace default), Pi-Plane's own storage otherwise. See
    ``libraries.project_target``.
    """
    target = project_target(project)
    if target.library is not None:
        return SharePointStore(library=target.library), target.library, target
    return NativeStore(request=request), None, target


def store_for_document(document, *, request=None, client_options=None):
    """The store that keeps an existing document; SharePoint raises ``not_configured`` when it is switched off."""
    if document.provider == DocumentProvider.SHAREPOINT:
        return SharePointStore(library=document.library, client_options=client_options)
    return NativeStore(request=request)


# ---------------------------------------------------------------------- reading


def latest_version(document):
    return DocumentVersion.objects.filter(document=document).order_by("-number").first()


def external_change(document, version, store=None):
    """
    Whether the file was changed outside Pi-Plane since `version` (the latest one): True or False, or None when the
    store could not be asked (the answer is then unknown, not "no").
    """
    if version is None:
        return False
    try:
        store = store or store_for_document(document)
        return changed_since(version, store.live_state(document))
    except DocumentStoreError:
        return None


# ---------------------------------------------------------------------- uploading


def _clean_upload(name, mime_type, size):
    name = str(name or "").strip()
    if not name or len(name) > MAX_NAME_LENGTH:
        raise DocumentRequestError("The file needs a name of at most 255 characters.", code="invalid_name")
    if not isinstance(mime_type, str) or mime_type not in settings.ATTACHMENT_MIME_TYPES:
        raise DocumentRequestError("This type of file cannot be uploaded.", code="invalid_type")
    try:
        size = int(size)
    except (TypeError, ValueError):
        size = 0
    if size <= 0:
        raise DocumentRequestError("The size of the file must be a whole number of bytes above 0.", code="invalid_size")
    return name, mime_type, size


def begin_upload(
    *,
    project,
    user,
    name,
    mime_type,
    size,
    issue=None,
    document=None,
    replace_external_change=False,
    require_sharepoint=False,
    request=None,
):
    """
    Prepare the upload of a new document (`document` None, optionally of `issue`) or of a new version of
    `document`. Returns ``{"upload_id", "upload_token", "upload", "provider"}``.

    A new version of a file that was changed outside Pi-Plane since its latest version is refused with
    ``changed_externally`` unless `replace_external_change`: the owner first decides whether to adopt that change.
    `require_sharepoint` (new documents; B5, attachments in SharePoint) refuses with ``sharepoint_unavailable``
    instead of falling back to Pi-Plane's own storage when the project's documents do not go to SharePoint.
    """
    name, mime_type, size = _clean_upload(name, mime_type, size)
    if document is not None:
        if mime_type != document.mime_type:
            raise DocumentRequestError(
                "A new version must be the same type of file as the document.", code="type_changed"
            )
        store = store_for_document(document, request=request)
        library = document.library
        latest = latest_version(document)
        live = store.live_state(document) if latest is not None else None
        if latest is not None and changed_since(latest, live) and not replace_external_change:
            raise DocumentRequestError(
                "The file was changed in SharePoint after its latest version. Adopt that change as a version, "
                "or confirm that the upload replaces it.",
                code="changed_externally",
                http_status=409,
            )
        base_tag = live.content_tag if live is not None else (latest.content_tag if latest else "")
        upload_request = UploadRequest(
            workspace_id=str(project.workspace_id),
            name=document.name,
            mime_type=mime_type,
            size=size,
            drive_id=document.external_drive_id,
            item_id=document.external_item_id,
            base_content_tag=base_tag,
        )
    else:
        store, library, target = store_for_new_document(project, request=request)
        if require_sharepoint and store.provider != DocumentProvider.SHAREPOINT:
            raise DocumentRequestError(
                "This project does not keep its documents in SharePoint.",
                code="sharepoint_unavailable",
                http_status=409,
            )
        upload_request = UploadRequest(
            workspace_id=str(project.workspace_id),
            name=name,
            mime_type=mime_type,
            size=size,
            folder=target.item_folder(project.identifier, issue.sequence_id if issue is not None else None),
        )

    planned = store.begin_upload(upload_request)
    upload_id = str(uuid4())
    token = signing.dumps(
        {
            "upload_id": upload_id,
            "workspace_id": str(project.workspace_id),
            "project_id": str(project.id),
            "user_id": str(user.id),
            "issue_id": str(issue.id) if issue is not None else None,
            "document_id": str(document.id) if document is not None else None,
            "name": name,
            "mime_type": mime_type,
            "size": size,
            "provider": store.provider,
            "library_id": str(library.id) if library is not None else None,
            "state": planned.state,
        },
        salt=UPLOAD_TOKEN_SALT,
        compress=True,
    )
    return {
        "upload_id": upload_id,
        "upload_token": token,
        "upload": planned.target.as_dict(),
        "provider": store.provider,
    }


def _read_token(token, *, project, user) -> dict:
    try:
        payload = signing.loads(str(token or ""), salt=UPLOAD_TOKEN_SALT, max_age=UPLOAD_TOKEN_MAX_AGE)
    except signing.SignatureExpired:
        raise DocumentRequestError("This upload has expired. Start it again.", code="upload_expired") from None
    except signing.BadSignature:
        raise DocumentRequestError("This is not a valid upload.", code="invalid_upload_token") from None
    if payload.get("project_id") != str(project.id) or payload.get("user_id") != str(user.id):
        raise DocumentRequestError("This is not a valid upload.", code="invalid_upload_token")
    return payload


def _next_number(document) -> int:
    # Soft-deleted versions keep their numbers: a number is never given twice
    highest = DocumentVersion.all_objects.filter(document=document).aggregate(highest=Max("number"))["highest"]
    return (highest or 0) + 1


def _record_version(document, stored, *, user, mime_type, sha256="", source, upload_id=None):
    return DocumentVersion.objects.create(
        document=document,
        project_id=document.project_id,
        workspace_id=document.workspace_id,
        number=_next_number(document),
        mime_type=mime_type,
        size=stored.size,
        storage_key=stored.storage_key,
        external_version_id=stored.external_version_id,
        etag=stored.etag,
        content_tag=stored.content_tag,
        sha256=sha256,
        checksum_status=ChecksumStatus.PENDING,
        source=source,
        upload_id=upload_id,
        uploaded_by=user,
        uploaded_at=timezone.now(),
    )


def _schedule_checksum(version):
    from plane.bgtasks.document_checksum_task import verify_document_version_checksum

    version_id = str(version.id)
    transaction.on_commit(lambda: verify_document_version_checksum.delay(version_id))


def finish_upload(*, project, user, token, sha256, request=None):
    """Record the version an upload made (and its document, for a first version). Returns the ``DocumentVersion``."""
    payload = _read_token(token, project=project, user=user)
    sha256 = str(sha256 or "").strip().lower()
    if not _SHA256_RE.fullmatch(sha256):
        raise DocumentRequestError(
            "The SHA-256 of the file is required, as 64 hexadecimal characters.", code="invalid_sha256"
        )
    existing = DocumentVersion.objects.filter(upload_id=payload["upload_id"]).select_related("document").first()
    if existing is not None:
        return existing

    document = None
    if payload.get("document_id"):
        document = Document.objects.filter(pk=payload["document_id"], project=project).first()
        if document is None:
            raise DocumentRequestError("The document no longer exists.", code="document_missing", http_status=404)
        store = store_for_document(document, request=request)
    elif payload["provider"] == DocumentProvider.SHAREPOINT:
        library = DocumentLibrary.objects.filter(pk=payload.get("library_id")).first()
        store = SharePointStore(library=library)
    else:
        store = NativeStore(request=request)

    stored = store.finish_upload(payload["state"], size=payload["size"])

    try:
        with transaction.atomic():
            if document is None:
                document = Document.objects.create(
                    project=project,
                    workspace_id=project.workspace_id,
                    issue_id=payload.get("issue_id"),
                    name=stored.name or payload["name"],
                    mime_type=payload["mime_type"],
                    provider=payload["provider"],
                    library_id=payload.get("library_id"),
                    external_drive_id=stored.external_drive_id,
                    external_item_id=stored.external_item_id,
                    web_url=stored.web_url,
                )
            else:
                # The lock makes concurrent uploads of one document take consecutive numbers
                document = Document.objects.select_for_update().get(pk=document.pk)
            version = _record_version(
                document,
                stored,
                user=user,
                mime_type=payload["mime_type"],
                sha256=sha256,
                source=DocumentVersionSource.UPLOAD,
                upload_id=payload["upload_id"],
            )
            _schedule_checksum(version)
    except IntegrityError:
        # The same upload finished at the same moment by another request
        existing = DocumentVersion.objects.filter(upload_id=payload["upload_id"]).first()
        if existing is None:
            raise
        return existing
    return version


def adopt_external_change(document, *, user):
    """
    Record the file as it now is in the storage as a new version (it was changed outside Pi-Plane). The checksum
    check then records its SHA-256. Refused with ``nothing_to_adopt`` when the file is still the latest version.
    """
    store = store_for_document(document)
    latest = latest_version(document)
    if latest is not None and not changed_since(latest, store.live_state(document)):
        raise DocumentRequestError(
            "The file has not changed since its latest version.", code="nothing_to_adopt", http_status=409
        )
    stored = store.current_file(document)
    with transaction.atomic():
        locked = Document.objects.select_for_update().get(pk=document.pk)
        version = _record_version(
            locked, stored, user=user, mime_type=document.mime_type, source=DocumentVersionSource.ADOPTED
        )
        _schedule_checksum(version)
    return version


def link_existing_file(*, project, issue, user, library, stored, mime_type):
    """
    The document for a file that is already in the library (B5, "Link existing SharePoint file"): nothing is copied.
    `stored` is what the store says about the file now. A document of this work item that already points at the file
    is reused. A new document records the file as it is as a first version of source ``adopted``, whose SHA-256 the
    checksum check then records (the browser never saw the bytes). Returns ``(document, latest version)``.
    """
    with transaction.atomic():
        document = (
            Document.objects.select_for_update()
            .filter(
                project=project,
                issue=issue,
                provider=DocumentProvider.SHAREPOINT,
                external_drive_id=stored.external_drive_id,
                external_item_id=stored.external_item_id,
            )
            .first()
        )
        if document is None:
            document = Document.objects.create(
                project=project,
                workspace_id=project.workspace_id,
                issue=issue,
                name=stored.name,
                mime_type=mime_type,
                provider=DocumentProvider.SHAREPOINT,
                library=library,
                external_drive_id=stored.external_drive_id,
                external_item_id=stored.external_item_id,
                web_url=stored.web_url,
            )
        version = latest_version(document)
        if version is None:
            version = _record_version(
                document, stored, user=user, mime_type=document.mime_type, source=DocumentVersionSource.ADOPTED
            )
            _schedule_checksum(version)
    return document, version


# ---------------------------------------------------------------------- removing a file


@dataclass(frozen=True)
class PurgeResult:
    """What removing the file of a version did: whether the storage still has bytes, and whether the document went."""

    remote_file_remains: bool
    document_retired: bool


def purge_version(document, version, *, request=None) -> PurgeResult:
    """
    Remove the file of a version for good: its bytes from the store, its remarks and replies, and everything that
    points at the bytes. The row stays (``purged_at``) so that the number is never reused. A document left with no
    version that is kept is retired: the document and its attachment row go, so no name of it is left to see. Run it
    inside ``transaction.atomic()``; the bytes are removed first, and removing them again is harmless.

    A store that cannot remove the bytes (SharePoint, the current version of a file that has other versions) leaves
    them and says so in ``remote_file_remains``; the version is purged in Pi-Plane all the same, so nobody can open it.
    """
    if version.purged_at is not None:
        return PurgeResult(remote_file_remains=False, document_retired=False)
    others = DocumentVersion.objects.filter(document=document, purged_at__isnull=True).exclude(pk=version.pk)
    others_remain = others.exists()
    first = DocumentVersion.all_objects.filter(document=document).order_by("number").first()
    owns_file = first is None or first.source == DocumentVersionSource.UPLOAD
    store = store_for_document(document, request=request)
    gone = store.delete_version(document, version, others_remain=others_remain, owns_file=owns_file)

    # Hard delete: a soft-deleted remark would keep its text in the database
    DocumentAnnotation.all_objects.filter(document_version=version).delete()
    now = timezone.now()
    DocumentVersion.all_objects.filter(pk=version.pk).update(
        purged_at=now, storage_key="", external_version_id="", etag="", content_tag="", sha256="", updated_at=now
    )
    version.purged_at = now
    retired = not others_remain
    if retired:
        Document.objects.filter(pk=document.pk).update(deleted_at=now)
        FileAsset.objects.filter(
            external_source=DOCUMENT_ATTACHMENT_SOURCE, external_id=str(document.id), deleted_at__isnull=True
        ).update(deleted_at=now)
    return PurgeResult(remote_file_remains=not gone, document_retired=retired)
