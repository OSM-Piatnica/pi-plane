# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""
Reasons and answers of a request for corrections (roadmap step C8b, SPEC-05: "przy każdym NOK poprawione /
wyjaśnione", "w kolejnej rundzie oceniający widzi swoją uwagę i odpowiedź ownera"). See ``docs/acceptance.md``.

A request for corrections is made on one version. Its **items** are the reason it was given with (the comment, when
there is one) and every remark on the version's document that was open when it was made (each remark has its own
text and author). On the next version the owner answers each item: **fixed**, or **explained** with a short text.
The answers belong to the request; the approvers read them next to the new version. Nothing here changes what
unlocks a step: the engine rules (carry, reset, the pause after corrections, ``review_blocked``) are untouched.
"""

from __future__ import annotations

from django.db.models import Q
from django.utils import timezone

from plane.db.models import (
    ApprovalEventVerb,
    ApprovalVersion,
    CorrectionAnswer,
    CorrectionAnswerOutcome,
    CorrectionRequest,
    DocumentAnnotation,
)
from plane.utils.approval.notifications import CORRECTIONS_ANSWERED, queue_approval_notifications
from plane.utils.approval.service import ApprovalRequestError, _lock, can_configure, latest_version, record
from plane.utils.approval.withdrawal import steps_needing_approval

MAX_ANSWER_LENGTH = 1000
MAX_ANSWERS = 200

GENERAL = "reason"
REMARK = "remark"


def _id(value):
    return str(value) if value else None


def items_of(correction: CorrectionRequest) -> list[dict]:
    """
    The items of a request for corrections: its own reason first, then the remarks that were open when it was made
    (resolved afterwards or not), by page. ``annotation_id`` is None for the reason.
    """
    items = []
    if (correction.comment or "").strip():
        items.append(
            {
                "annotation_id": None,
                "kind": GENERAL,
                "page": None,
                "body": correction.comment,
                "author": _id(correction.requested_by_id),
                "resolved": False,
            }
        )
    document_version_id = correction.version.document_version_id
    if document_version_id is not None:
        remarks = (
            DocumentAnnotation.objects.filter(
                document_version_id=document_version_id,
                parent__isnull=True,
                created_at__lte=correction.created_at,
            )
            .filter(Q(resolved_at__isnull=True) | Q(resolved_at__gt=correction.created_at))
            .order_by("page", "created_at")
        )
        for remark in remarks:
            items.append(
                {
                    "annotation_id": str(remark.id),
                    "kind": REMARK,
                    "page": remark.page,
                    "body": remark.body,
                    "author": _id(remark.author_id),
                    "resolved": remark.resolved_at is not None,
                }
            )
    return items


def answer_json(answer: CorrectionAnswer) -> dict:
    return {
        "outcome": answer.outcome,
        "text": answer.text,
        "answered_by": _id(answer.answered_by_id),
        "answered_at": answer.answered_at,
    }


def correction_json(correction: CorrectionRequest) -> dict:
    """A request for corrections with its items, each with the owner's answer (None until given)."""
    answers = {_id(answer.annotation_id): answer for answer in correction.answers.all()}
    items = [
        {**item, "answer": answer_json(answers[item["annotation_id"]]) if item["annotation_id"] in answers else None}
        for item in items_of(correction)
    ]
    return {
        "id": str(correction.id),
        "version": correction.version.number,
        "requested_by": _id(correction.requested_by_id),
        "comment": correction.comment,
        "created_at": correction.created_at,
        "items": items,
        "answered_count": sum(1 for item in items if item["answer"] is not None),
    }


def previous_version(version: ApprovalVersion) -> ApprovalVersion | None:
    """The version before this one that was not withdrawn."""
    return (
        ApprovalVersion.objects.filter(
            approval_id=version.approval_id, number__lt=version.number, withdrawn_at__isnull=True
        )
        .order_by("-number")
        .first()
    )


def previous_corrections(version: ApprovalVersion) -> dict | None:
    """
    What the approvers read next to a version: the requests for corrections made on the version before it, with the
    owner's answers. None when there is no such request.
    """
    previous = previous_version(version)
    if previous is None:
        return None
    requests = list(
        previous.correction_requests.select_related("version").prefetch_related("answers").order_by("created_at")
    )
    if not requests:
        return None
    return {"version": previous.number, "requests": [correction_json(correction) for correction in requests]}


def clean_answers(payload, valid_ids) -> list[dict]:
    """
    The answers of a request, checked (no database): ``[{"annotation_id"?, "outcome", "text"?}]`` about items whose
    ``annotation_id`` is in ``valid_ids`` (None is the request's own reason). An item is answered once per request,
    "explained" needs a text.
    """
    if not isinstance(payload, list) or not payload:
        raise ApprovalRequestError("invalid_answers", "Send a list of answers.")
    if len(payload) > MAX_ANSWERS:
        raise ApprovalRequestError("invalid_answers", "Too many answers.")
    seen, cleaned = set(), []
    for entry in payload:
        if not isinstance(entry, dict):
            raise ApprovalRequestError("invalid_answers", "Each answer must be an object.")
        annotation_id = str(entry["annotation_id"]) if entry.get("annotation_id") else None
        if annotation_id not in valid_ids:
            raise ApprovalRequestError("unknown_item", "An answer is not about an item of this request.", 404)
        if annotation_id in seen:
            raise ApprovalRequestError("invalid_answers", "An item can be answered once in a request.")
        seen.add(annotation_id)
        outcome = entry.get("outcome")
        if outcome not in CorrectionAnswerOutcome.values:
            raise ApprovalRequestError("invalid_outcome", "An answer is either fixed or explained.")
        text = str(entry.get("text") or "").strip()
        if len(text) > MAX_ANSWER_LENGTH:
            raise ApprovalRequestError("answer_too_long", f"An answer has at most {MAX_ANSWER_LENGTH} characters.")
        if outcome == CorrectionAnswerOutcome.EXPLAINED and not text:
            raise ApprovalRequestError("explanation_required", "Explain why the item was left as it was.")
        cleaned.append({"annotation_id": annotation_id, "outcome": outcome, "text": text})
    return cleaned


def answer_corrections(approval, correction_id, actor, payload) -> CorrectionRequest:
    """
    Record the owner's answers to the items of the request for corrections made on the version before the latest one:
    ``[{"annotation_id"?, "outcome": "fixed" | "explained", "text"?}]``, an answer replacing an earlier one to the same
    item. Owners and project admins answer; the approvers of the steps that need approval on the latest version hear
    about it. Run inside ``transaction.atomic()``.
    """
    approval = _lock(approval)
    if not can_configure(approval, actor):
        raise ApprovalRequestError(
            "not_allowed", "Only an owner of the acceptance or a project admin can do this.", 403
        )
    correction = (
        CorrectionRequest.objects.select_related("version").filter(pk=correction_id, version__approval=approval).first()
    )
    if correction is None:
        raise ApprovalRequestError("not_found", "Request for corrections not found.", 404)
    latest = latest_version(approval)
    if latest is None or previous_version(latest) is None or previous_version(latest).id != correction.version_id:
        raise ApprovalRequestError(
            "request_not_current",
            "Answers are given on the version after the one corrections were requested on.",
            409,
        )
    cleaned = clean_answers(payload, {item["annotation_id"] for item in items_of(correction)})
    now = timezone.now()
    for entry in cleaned:
        CorrectionAnswer.objects.update_or_create(
            correction_request=correction,
            annotation_id=entry["annotation_id"],
            defaults={
                "outcome": entry["outcome"],
                "text": entry["text"],
                "answered_by": actor,
                "answered_at": now,
                "project_id": approval.project_id,
                "workspace_id": approval.workspace_id,
            },
        )
    record(
        approval,
        ApprovalEventVerb.CORRECTIONS_ANSWERED,
        actor,
        version=latest,
        payload={
            "number": latest.number,
            "request_version": correction.version.number,
            "count": len(cleaned),
            "fixed": sum(1 for entry in cleaned if entry["outcome"] == CorrectionAnswerOutcome.FIXED),
            "explained": sum(1 for entry in cleaned if entry["outcome"] == CorrectionAnswerOutcome.EXPLAINED),
        },
        comment=f"answered the corrections requested on version {correction.version.number}",
    )
    needing = steps_needing_approval(
        latest.workflow_snapshot, latest.decisions.filter(carried=True).values_list("step_id", flat=True)
    )
    queue_approval_notifications(
        approval,
        actor,
        latest,
        [{"event": CORRECTIONS_ANSWERED, "step_ids": needing, "count": len(cleaned)}],
    )
    return correction
