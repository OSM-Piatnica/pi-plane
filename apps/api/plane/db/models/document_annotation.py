# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""
Remarks on a version of a document: a comment on a page, at a point, or on a marked area, with replies. They belong
to one immutable ``DocumentVersion`` and one of its pages and never move to the next version. See
``docs/annotations.md``.

Stored as rows rather than as the XFDF text the Studio opakowań prototype keeps, so they can be queried (acceptance
counts the open ones, notifications can name them); the XFDF and "PDF with comments" exports are built in the
browser from these rows (``packages/utils/src/annotations``).
"""

from django.conf import settings
from django.db import models
from django.db.models import Q

from .project import ProjectBaseModel


class DocumentAnnotationKind(models.TextChoices):
    """Where a remark points. A reply has no place of its own: it follows its parent."""

    PAGE = "page", "Page comment"
    PIN = "pin", "Comment at a point"
    RECT = "rect", "Marked area"
    REPLY = "reply", "Reply"


class DocumentAnnotation(ProjectBaseModel):
    """
    One remark or reply on a page of a document version.

    Coordinates are relative to the page, from 0 to 1 with the origin at the top left, so they scale with it: ``x``
    and ``y`` for a pin, ``x``, ``y``, ``w`` and ``h`` for an area, all 0 for a page comment and a reply. ``page`` is
    1-based; a reply copies its parent's. Only remarks (not replies) are resolved and reopened.
    """

    document_version = models.ForeignKey("db.DocumentVersion", on_delete=models.CASCADE, related_name="annotations")
    parent = models.ForeignKey("self", on_delete=models.CASCADE, null=True, blank=True, related_name="replies")
    page = models.PositiveIntegerField(default=1)
    kind = models.CharField(max_length=10, choices=DocumentAnnotationKind.choices)
    x = models.FloatField(default=0)
    y = models.FloatField(default=0)
    w = models.FloatField(default=0)
    h = models.FloatField(default=0)
    body = models.TextField()
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="document_annotations"
    )
    # Set when the body was last changed; resolving does not count as an edit
    edited_at = models.DateTimeField(null=True, blank=True)
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="resolved_document_annotations",
    )
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Document Annotation"
        verbose_name_plural = "Document Annotations"
        db_table = "document_annotations"
        ordering = ("page", "created_at")
        indexes = [
            models.Index(fields=["document_version", "page"], name="doc_annot_version_page_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=(Q(parent__isnull=True) & ~Q(kind="reply")) | (Q(parent__isnull=False) & Q(kind="reply")),
                name="document_annotation_reply_has_parent",
            ),
        ]

    def __str__(self):
        return f"{self.document_version_id} p{self.page} {self.kind}"

    @property
    def is_resolved(self) -> bool:
        return self.resolved_at is not None
