# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""
SharePoint files as ordinary work item attachments (B5). See ``docs/document-store.md``.

A document of the store becomes an attachment through a ``FileAsset`` row of the work item (``ISSUE_ATTACHMENT``,
``is_uploaded``, no object in the bucket) whose ``external_source`` is ``DOCUMENT_ATTACHMENT_SOURCE`` and whose
``external_id`` is the document's ID. The row is what attachment lists, ``attachment_count`` and the activity feed
already read, so the two kinds sit in one list; the document keeps the versions, the checksum and the link to
SharePoint. Removing the attachment removes the row only: the ``Document`` and the file in SharePoint stay.

Linking an existing file never copies it, and never reaches outside the library's root folder: every path is
relative to it, made of names the client accepts (no ``..``), and a pasted address must be on the library's own
host and below its root folder.
"""

import mimetypes
from dataclasses import dataclass
from urllib.parse import parse_qs, unquote, urlsplit

from django.conf import settings

from plane.db.models import FileAsset
from plane.db.models.document import (
    DOCUMENT_ATTACHMENT_SOURCE,
    Document,
    DocumentVersion,
)
from plane.utils.sharepoint.client import MAX_DRIVE_PATH_SEGMENTS, validate_item_name
from plane.utils.sharepoint.errors import SharePointInputError

from .libraries import folder_segments, project_target


class AttachmentLinkError(Exception):
    """A request to link a SharePoint file that cannot be done as asked; the message is safe to show."""

    def __init__(self, message: str, *, code: str, http_status: int = 400):
        super().__init__(message)
        self.message = message
        self.code = code
        self.http_status = http_status


# A few types the system's list of types does not always know
_EXTRA_TYPES = {
    ".pdf": "application/pdf",
    ".doc": "application/msword",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".xls": "application/vnd.ms-excel",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".ppt": "application/vnd.ms-powerpoint",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".md": "text/markdown",
    ".rtf": "application/rtf",
    ".odt": "application/vnd.oasis.opendocument.text",
    ".ods": "application/vnd.oasis.opendocument.spreadsheet",
    ".odp": "application/vnd.oasis.opendocument.presentation",
    ".webp": "image/webp",
}


def mime_type_for(name: str) -> str:
    """The type of a file by its name, when attachments accept that type; "" otherwise."""
    lowered = str(name or "").lower()
    extension = "." + lowered.rsplit(".", 1)[-1] if "." in lowered else ""
    guessed = _EXTRA_TYPES.get(extension) or mimetypes.guess_type(lowered)[0] or ""
    # The settings list takes "application/octet-stream" (for .obj files), and `mimetypes` answers it for .exe and
    # other binaries it knows no better: a generic type says nothing about what the file is, so it is not accepted.
    if guessed == "application/octet-stream":
        return ""
    return guessed if guessed in settings.ATTACHMENT_MIME_TYPES else ""


# ---------------------------------------------------------------------- where a SharePoint attachment may go


@dataclass(frozen=True)
class AttachmentTarget:
    """Whether SharePoint attachments are available for a project and, when not, why."""

    library: object | None
    # "" when available; else "sharepoint_off", "no_library" or "chosen" (the project keeps its files in Pi-Plane)
    reason: str = ""

    @property
    def available(self) -> bool:
        return self.library is not None


def attachment_target(project, *, sharepoint_enabled: bool | None = None) -> AttachmentTarget:
    """The library SharePoint attachments of `project` go to and are linked from: the library of its documents."""
    target = project_target(project, sharepoint_enabled=sharepoint_enabled)
    if target.library is None:
        return AttachmentTarget(None, target.native_reason)
    return AttachmentTarget(target.library)


# ---------------------------------------------------------------------- paths inside the library


def clean_relative_path(value) -> tuple[str, ...]:
    """
    `value` as the parts of a path from the library's root folder, or AttachmentLinkError. Parts are checked with the
    client's own name rule, so ``..``, ``.``, and names with forbidden characters never reach a Graph address.
    """
    text = str(value or "").replace("\\", "/")
    parts = [part.strip() for part in text.split("/") if part.strip()]
    if len(parts) > MAX_DRIVE_PATH_SEGMENTS:
        raise AttachmentLinkError("This path is nested too deep.", code="invalid_path")
    for part in parts:
        try:
            validate_item_name(part)
        except SharePointInputError:
            raise AttachmentLinkError(
                "This is not a path SharePoint files can be linked from.", code="invalid_path"
            ) from None
    return tuple(parts)


def _pasted_segments(path: str) -> list[str]:
    # Split first, decode after: an encoded slash must not turn into a new part of the path
    decoded = (unquote(raw).strip() for raw in path.split("/"))
    return [segment for segment in decoded if segment]


def _starts_with(segments, prefix) -> bool:
    return len(segments) >= len(prefix) and all(a.casefold() == b.casefold() for a, b in zip(segments, prefix))


def relative_path_from_url(library, url) -> tuple[str, ...]:
    """
    The path from the library's root folder of the file a pasted SharePoint address names, or AttachmentLinkError.

    The address is never requested. It must be https, without credentials or a port, on exactly the host of the
    library, and its path must lie below the library's address and root folder. Both a direct file address and the
    library's own "AllItems.aspx?id=/sites/.../file.pdf" form are understood. A sharing link (``/:b:/s/...``) is
    not: it names no path. What is left is turned into a path with the name rule of ``clean_relative_path``; the
    caller then asks Graph for exactly that path of the library's drive, so no other address is ever fetched.
    """
    invalid = AttachmentLinkError(
        "Paste the address of a file in the library this project uses, as SharePoint shows it in the browser.",
        code="invalid_url",
    )
    outside = AttachmentLinkError(
        "This address is not in the SharePoint library of this project.", code="outside_library"
    )
    text = str(url or "").strip()
    if not text or len(text) > 2000 or "\\" in text or any(ord(char) < 32 or ord(char) == 127 for char in text):
        raise invalid
    try:
        parts = urlsplit(text)
        port = parts.port
    except ValueError:
        raise invalid from None
    base = urlsplit(str(library.web_url or ""))
    if not base.hostname:
        raise AttachmentLinkError(
            "This library has no address, so a file cannot be found by its address. Pick it from the list.",
            code="url_unavailable",
        )
    if parts.scheme.lower() != "https" or parts.username is not None or parts.password is not None:
        raise invalid
    if port not in (None, 443) or (parts.hostname or "").lower() != base.hostname.lower():
        raise outside

    path = parts.path
    if path.rsplit("/", 1)[-1].lower().endswith(".aspx"):
        # "…/Forms/AllItems.aspx?id=/sites/Projects/Shared Documents/Folder/file.pdf"
        raw_id = (parse_qs(parts.query).get("id") or [""])[0]
        if not raw_id.startswith("/"):
            raise invalid
        path = raw_id
    segments = _pasted_segments(path)
    if segments and segments[0].startswith(":"):
        raise AttachmentLinkError(
            "This is a sharing link. Open the file in SharePoint and copy the address from the browser, or pick the "
            "file from the list.",
            code="sharing_link",
        )
    library_segments = _pasted_segments(base.path)
    root_segments = folder_segments(library.root_path)
    if not _starts_with(segments, [*library_segments, *root_segments]):
        raise outside
    relative = segments[len(library_segments) + len(root_segments) :]
    if not relative:
        raise AttachmentLinkError("This address is a folder, not a file.", code="not_a_file")
    return clean_relative_path("/".join(relative))


def join_relative(parts) -> str:
    return "/".join(parts)


# ---------------------------------------------------------------------- browsing


def browse_entries(store, relative: tuple[str, ...]) -> list[dict]:
    """
    The folders and files directly in a folder of the library, folders first. A file says whether it can be
    linked (a name the client accepts and a type attachments accept). Folders whose names cannot be used in a path
    are left out, as they could not be opened.
    """
    entries = []
    root_listing = not relative and not folder_segments(store.library.root_path)
    for item in store.list_folder(join_relative(relative)):
        try:
            validate_item_name(item.name)
            name_ok = True
        except SharePointInputError:
            name_ok = False
        if item.is_folder and (not name_ok or (root_listing and item.name.lower() == "forms")):
            # Unusable names, and the library's own system folder
            continue
        entry = {
            "name": item.name,
            "path": join_relative([*relative, item.name]),
            "is_folder": item.is_folder,
            "web_url": item.web_url,
        }
        if not item.is_folder:
            mime = mime_type_for(item.name)
            entry.update({"size": item.size, "mime_type": mime, "linkable": name_ok and bool(mime) and item.size > 0})
        entries.append(entry)
    entries.sort(key=lambda entry: (not entry["is_folder"], entry["name"].casefold()))
    return entries


# ---------------------------------------------------------------------- the attachment rows


def is_document_attachment(asset) -> bool:
    return asset.external_source == DOCUMENT_ATTACHMENT_SOURCE


def attached_documents(assets) -> dict:
    """
    ``{document id (str): (document, latest version or None)}`` for the document attachments among `assets`, in two
    queries.
    """
    ids = [asset.external_id for asset in assets if is_document_attachment(asset) and asset.external_id]
    if not ids:
        return {}
    documents = {str(document.id): document for document in Document.objects.filter(pk__in=ids)}
    latest = {}
    for version in DocumentVersion.objects.filter(document_id__in=list(documents), purged_at__isnull=True).order_by(
        "document_id", "-number"
    ):
        latest.setdefault(str(version.document_id), version)
    return {key: (document, latest.get(key)) for key, document in documents.items()}


def attachment_document(asset, documents=None):
    """(document, latest version) of a document attachment, or (None, None); `documents` is ``attached_documents``."""
    if not is_document_attachment(asset) or not asset.external_id:
        return None, None
    if documents is None:
        documents = attached_documents([asset])
    return documents.get(str(asset.external_id), (None, None))


def attach_document(*, issue, document, version, user):
    """
    The attachment row that makes `document` an attachment of `issue`: ``(asset, created)``. A document is attached
    to a work item once; attaching it again answers the row that is there.
    """
    existing = FileAsset.objects.filter(
        issue_id=issue.id,
        entity_type=FileAsset.EntityTypeContext.ISSUE_ATTACHMENT,
        external_source=DOCUMENT_ATTACHMENT_SOURCE,
        external_id=str(document.id),
    ).first()
    if existing is not None:
        return existing, False
    size = version.size if version is not None else 0
    asset = FileAsset.objects.create(
        workspace_id=issue.workspace_id,
        project_id=issue.project_id,
        issue_id=issue.id,
        created_by=user,
        entity_type=FileAsset.EntityTypeContext.ISSUE_ATTACHMENT,
        asset="",
        is_uploaded=True,
        size=size,
        attributes={"name": document.name, "type": document.mime_type, "size": size},
        external_source=DOCUMENT_ATTACHMENT_SOURCE,
        external_id=str(document.id),
    )
    return asset, True
