# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""
Remarks on document versions (C3 of the roadmap, ``docs/annotations.md``): validation, the rules of who may change
what, and counting the open ones.

Acceptance (C1) asks :func:`open_annotation_count` (or :func:`has_open_annotations`) whether a version has a remark
nobody resolved yet, the "at least one open annotation" of decision 2.
"""

from dataclasses import dataclass
import math

from django.db.models import QuerySet
from django.utils import timezone

from plane.db.models import DocumentAnnotation, DocumentAnnotationKind, DocumentVersion

# The Studio prototype's limit on the text of a remark
MAX_BODY_LENGTH = 2000
# A page number beyond any real document; the server cannot count pages without reading the file
MAX_PAGE = 100_000
# Rounding slack for coordinates computed in the browser
EPSILON = 1e-6
ANNOTATABLE_MIME_TYPES = frozenset({"application/pdf"})


def _document_version_id(version):
    """
    The ID of a document version from a ``DocumentVersion``, anything with a ``document_version_id`` (acceptance's
    ``ApprovalVersion``), or the ID itself.
    """
    if hasattr(version, "document_version_id"):
        return version.document_version_id
    return getattr(version, "pk", version)


def open_annotations(document_version) -> QuerySet:
    """The remarks of a version nobody has resolved (replies are not remarks of their own)."""
    version_id = _document_version_id(document_version)
    return DocumentAnnotation.objects.filter(
        document_version_id=version_id, parent__isnull=True, resolved_at__isnull=True
    )


def open_annotation_count(document_version) -> int:
    """How many remarks of a version (a ``DocumentVersion`` or its ID) are still open."""
    return open_annotations(document_version).count()


def has_open_annotations(document_version) -> bool:
    """Whether a version (a ``DocumentVersion`` or its ID) has at least one open remark."""
    return open_annotations(document_version).exists()


@dataclass
class AnnotationError(Exception):
    message: str
    code: str
    http_status: int = 400


def is_latest_version(version: DocumentVersion) -> bool:
    """Only the latest version of a document takes new remarks and changes; older ones are read-only."""
    latest = (
        DocumentVersion.objects.filter(document_id=version.document_id).order_by("-number").values_list("pk", flat=True)
    ).first()
    return latest == version.pk


def check_writable(version: DocumentVersion) -> None:
    if (version.mime_type or "").split(";")[0].strip().lower() not in ANNOTATABLE_MIME_TYPES:
        raise AnnotationError("Remarks can be added to PDF documents only.", "not_annotatable")
    if not is_latest_version(version):
        raise AnnotationError(
            "This is an older version; its remarks are read-only.", "version_read_only", http_status=409
        )


def clean_body(value) -> str:
    if not isinstance(value, str) or not value.strip():
        raise AnnotationError("Write the remark.", "invalid_body")
    body = value.strip()
    if len(body) > MAX_BODY_LENGTH:
        raise AnnotationError(f"A remark can have at most {MAX_BODY_LENGTH} characters.", "invalid_body")
    return body


def _number(value, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise AnnotationError(f"{name} must be a number.", "invalid_coordinates")
    return float(value)


def _unit(value: float) -> float:
    """A coordinate within the page, with rounding slack clamped away."""
    if value < -EPSILON or value > 1 + EPSILON:
        raise AnnotationError("The position must be on the page.", "invalid_coordinates")
    return min(1.0, max(0.0, value))


def clean_geometry(data: dict) -> dict:
    """``kind``, ``page`` and the relative coordinates of a new remark, validated and normalised."""
    kind = data.get("kind")
    if kind not in (DocumentAnnotationKind.PAGE, DocumentAnnotationKind.PIN, DocumentAnnotationKind.RECT):
        raise AnnotationError("kind must be page, pin or rect.", "invalid_kind")
    page = data.get("page")
    if isinstance(page, bool) or not isinstance(page, int) or page < 1 or page > MAX_PAGE:
        raise AnnotationError("page must be a page number from 1.", "invalid_page")
    geometry = {"kind": kind, "page": page, "x": 0.0, "y": 0.0, "w": 0.0, "h": 0.0}
    if kind == DocumentAnnotationKind.PAGE:
        return geometry
    geometry["x"] = _unit(_number(data.get("x"), "x"))
    geometry["y"] = _unit(_number(data.get("y"), "y"))
    if kind == DocumentAnnotationKind.RECT:
        w = _number(data.get("w"), "w")
        h = _number(data.get("h"), "h")
        if w <= 0 or h <= 0:
            raise AnnotationError("A marked area must have a size.", "invalid_coordinates")
        geometry["w"] = _unit(w)
        geometry["h"] = _unit(h)
        if geometry["x"] + geometry["w"] > 1 + EPSILON or geometry["y"] + geometry["h"] > 1 + EPSILON:
            raise AnnotationError("The marked area must be on the page.", "invalid_coordinates")
    return geometry


def create_annotation(*, version: DocumentVersion, user, data: dict) -> DocumentAnnotation:
    """A new remark (``kind``, ``page``, coordinates, ``body``) or, with ``parent``, a reply to one."""
    check_writable(version)
    body = clean_body(data.get("body"))
    parent_id = data.get("parent")
    if parent_id:
        parent = DocumentAnnotation.objects.filter(pk=parent_id, document_version=version, parent__isnull=True).first()
        if parent is None:
            raise AnnotationError("The remark to reply to was not found.", "invalid_parent", http_status=404)
        geometry = {"kind": DocumentAnnotationKind.REPLY, "page": parent.page, "parent": parent}
    else:
        geometry = clean_geometry(data)
    return DocumentAnnotation.objects.create(
        project_id=version.project_id,
        document_version=version,
        author=user,
        body=body,
        **geometry,
    )


def edit_annotation(annotation: DocumentAnnotation, *, user, data: dict) -> DocumentAnnotation:
    """Only the author changes the text; the place of a remark never changes."""
    check_writable(annotation.document_version)
    if annotation.author_id != user.id:
        raise AnnotationError("Only the author can change a remark.", "forbidden", http_status=403)
    annotation.body = clean_body(data.get("body"))
    annotation.edited_at = timezone.now()
    annotation.save(update_fields=["body", "edited_at", "updated_at", "updated_by"])
    return annotation


def set_resolved(annotation: DocumentAnnotation, *, user, resolved: bool, may_resolve_others: bool) -> bool:
    """Resolve or reopen a remark; answers whether anything changed. Guests resolve only their own remarks."""
    check_writable(annotation.document_version)
    if annotation.parent_id is not None:
        raise AnnotationError("A reply is not resolved on its own.", "invalid_kind")
    if not may_resolve_others and annotation.author_id != user.id:
        raise AnnotationError("You can resolve only your own remarks.", "forbidden", http_status=403)
    if annotation.is_resolved == resolved:
        return False
    annotation.resolved_at = timezone.now() if resolved else None
    annotation.resolved_by = user if resolved else None
    annotation.save(update_fields=["resolved_at", "resolved_by", "updated_at", "updated_by"])
    return True


def delete_annotation(annotation: DocumentAnnotation, *, user, is_project_admin: bool) -> None:
    """The author or a project admin removes a remark (with its replies) or a reply."""
    check_writable(annotation.document_version)
    if annotation.author_id != user.id and not is_project_admin:
        raise AnnotationError("Only the author or a project admin can remove a remark.", "forbidden", http_status=403)
    DocumentAnnotation.objects.filter(parent=annotation).delete()
    annotation.delete()
