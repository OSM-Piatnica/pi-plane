# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""
Acceptance of a work item of kind approval (roadmap step C1): the workflow, versions, decisions, requests for
corrections and history, under ``.../issues/<issue_id>/approval/``. See ``docs/acceptance.md``.

Who may do what: everyone who can see the work item reads, and so does a guest who sees only their own work items
when they approve one of its steps or own it (decision 3); the owners (assignees of the acceptance) and project
admins configure the workflow and add versions; only a step's approver approves it; an owner or the approver of a
currently available step requests corrections (decision 2 of the roadmap).
"""

# Django imports
from django.db import transaction
from django.shortcuts import get_object_or_404

# Third party imports
from rest_framework import status
from rest_framework.response import Response

# Module imports
from .. import BaseAPIView
from plane.app.permissions import ROLE, allow_permission, issue_hidden_from_guest
from plane.db.models import (
    Approval,
    ApprovalEvent,
    ApprovalStep,
    ApprovalVersion,
    DocumentVersion,
    Issue,
    IssueAssignee,
)
from plane.utils.approval import engine
from plane.utils.approval.delegation import delegable_step_ids
from plane.utils.approval.reasons import correction_json, previous_corrections
from plane.utils.approval.removal import removal_rule
from plane.utils.approval.withdrawal import can_withdraw, decided_on
from plane.utils.approval.service import (
    ApprovalRequestError,
    add_version,
    approve_step,
    can_configure,
    can_request_corrections,
    current_steps,
    engine_state,
    ensure_approval,
    is_approval_item,
    latest_version,
    replace_workflow,
    request_corrections,
)

ALL_ROLES = [ROLE.ADMIN, ROLE.MEMBER, ROLE.GUEST]


def _error(message, code, http_status=status.HTTP_400_BAD_REQUEST):
    return Response({"error": message, "error_code": code}, status=http_status)


def _request_error(error: ApprovalRequestError):
    return _error(error.message, error.code, error.http_status)


def _id(value):
    return str(value) if value else None


def decision_json(decision) -> dict:
    return {
        "step_id": str(decision.step_id),
        "decided_by": _id(decision.decided_by_id),
        "decided_at": decision.decided_at,
        "carried": decision.carried,
        "source_version": decision.source_version,
        "carried_from_version": decision.carried_from_version,
    }


def version_json(version, latest_number, detail=False, approval=None, user=None) -> dict:
    """
    One version. With `approval` and `user` it also says whether the person may remove the file of the version
    (``can_delete``) and whether they must give a reason (``delete_needs_reason``: somebody has decided on it).
    """
    document_version = version.document_version
    removed = version.file_removed_at is not None
    can_delete, needs_reason = False, False
    if approval is not None and user is not None and not removed:
        decided = decided_on(version)
        can_delete = removal_rule(approval, user, version, decided) is not None
        needs_reason = decided
    data = {
        "number": version.number,
        "is_latest": version.number == latest_number,
        "document_version_id": _id(version.document_version_id),
        "document_id": _id(document_version.document_id) if document_version else None,
        "document_version_number": document_version.number if document_version else None,
        "created_at": version.created_at,
        "created_by": _id(version.created_by_id),
        "review_blocked": version.review_blocked,
        "approved_at": version.approved_at,
        "approved_by": _id(version.approved_by_id),
        "step_count": len(version.workflow_snapshot or []),
        "decision_count": version.decisions.count(),
        "withdrawn_at": version.withdrawn_at,
        "withdrawn_by": _id(version.withdrawn_by_id),
        "file_removed_at": version.file_removed_at,
        "file_removed_by": _id(version.file_removed_by_id),
        "file_removal_reason": version.file_removal_reason,
        "can_delete": can_delete,
        "delete_needs_reason": needs_reason,
    }
    if detail:
        data["workflow"] = engine.snapshot(version.workflow_snapshot or [])
        data["decisions"] = [decision_json(decision) for decision in version.decisions.order_by("decided_at")]
        # C8b: each request with its items and the owner's answers, and what the version before it was sent back with
        data["correction_requests"] = [
            correction_json(correction)
            for correction in version.correction_requests.select_related("version")
            .prefetch_related("answers")
            .order_by("created_at")
        ]
        data["previous_corrections"] = previous_corrections(version)
    return data


def approval_json(approval, user) -> dict:
    """The acceptance as it is now: its steps with their status on the latest version, and what the caller may do."""
    steps = current_steps(approval)
    latest = latest_version(approval)
    state = engine_state(approval, steps=steps, latest=latest)
    decisions = {str(decision.step_id): decision for decision in latest.decisions.all()} if latest else {}
    available = engine.available_approvals(state["versions"][-1]) if state["versions"] else []
    available_ids = [step["id"] for step in available]
    return {
        "id": str(approval.id),
        "issue_id": str(approval.issue_id),
        "status": approval.status,
        "document_id": _id(approval.document_id),
        "current_version": latest.number if latest else None,
        "latest_version": version_json(latest, latest.number, approval=approval, user=user) if latest else None,
        "steps": [
            {
                "id": str(step.id),
                "issue_id": str(step.issue_id),
                "sequence_id": step.issue.sequence_id,
                "name": step.name,
                "approver_id": _id(step.approver_id),
                "due_date": step.issue.target_date,
                "unlock_mode": step.unlock_mode,
                "depends_on": sorted(str(other.id) for other in step.depends_on.all()),
                "restart_on_new_version": step.restart_on_new_version,
                "status": engine.step_status(state, str(step.id)),
                "decision": decision_json(decisions[str(step.id)]) if str(step.id) in decisions else None,
            }
            for step in steps
        ],
        "available_step_ids": available_ids,
        "my_available_step_ids": [step["id"] for step in available if step.get("approver") == str(user.id)],
        "delegable_step_ids": delegable_step_ids(approval, steps, user),
        "can_configure": can_configure(approval, user),
        "can_request_corrections": can_request_corrections(approval, user, state),
        "can_withdraw_version": can_withdraw(approval, user, latest),
    }


def _takes_part(issue, user) -> bool:
    """
    Whether a guest who sees only their own work items may still reach this acceptance: they approve one of its steps
    or are one of its owners (decision 3: guests can be approvers).
    """
    if ApprovalStep.objects.filter(approval__issue=issue, approver=user, issue__deleted_at__isnull=True).exists():
        return True
    return IssueAssignee.objects.filter(issue=issue, assignee=user, deleted_at__isnull=True).exists()


class _ApprovalView(BaseAPIView):
    def _load(self, request, slug, project_id, issue_id):
        """(approval, error): the acceptance of the work item, created on first use for an approval work item."""
        issue = get_object_or_404(
            Issue.objects.select_related("type", "project"), workspace__slug=slug, project_id=project_id, pk=issue_id
        )
        if issue_hidden_from_guest(request, slug, project_id, issue_id) and not _takes_part(issue, request.user):
            return None, _error("You are not allowed to view this work item.", "forbidden", status.HTTP_403_FORBIDDEN)
        if not is_approval_item(issue):
            return None, _error("This work item is not an acceptance.", "not_an_approval", status.HTTP_404_NOT_FOUND)
        approval = Approval.objects.select_related("issue").filter(issue=issue).first()
        if approval is None:
            # A work item made by a path without the creation hook (an import, a draft) gets it now
            try:
                with transaction.atomic():
                    approval = ensure_approval(issue, request.user)
            except ApprovalRequestError as error:
                return None, _request_error(error)
        return approval, None

    def _denied_configure(self, approval, user):
        if not can_configure(approval, user):
            return _error(
                "Only an owner of the acceptance or a project admin can do this.",
                "not_allowed",
                status.HTTP_403_FORBIDDEN,
            )
        return None


class ApprovalEndpoint(_ApprovalView):
    """GET: the acceptance with its steps, the latest version and what the caller may do."""

    @allow_permission(ALL_ROLES)
    def get(self, request, slug, project_id, issue_id):
        approval, error = self._load(request, slug, project_id, issue_id)
        if error:
            return error
        return Response(approval_json(approval, request.user))


class ApprovalWorkflowEndpoint(_ApprovalView):
    """
    GET reads the workflow; PUT replaces it: ``{"steps": [{"id"?, "key"?, "name", "approver_id", "due_date"?,
    "unlock_mode"?, "depends_on"?, "restart_on_new_version"?}]}``. Answers the acceptance, with ``reset`` (the
    approvals of the latest version were reset) and ``changed``.
    """

    @allow_permission(ALL_ROLES)
    def get(self, request, slug, project_id, issue_id):
        approval, error = self._load(request, slug, project_id, issue_id)
        if error:
            return error
        return Response(approval_json(approval, request.user))

    @allow_permission(ALL_ROLES)
    def put(self, request, slug, project_id, issue_id):
        approval, error = self._load(request, slug, project_id, issue_id)
        if error:
            return error
        denied = self._denied_configure(approval, request.user)
        if denied:
            return denied
        payload = request.data.get("steps") if isinstance(request.data, dict) else None
        try:
            with transaction.atomic():
                result = replace_workflow(approval, payload, request.user)
        except ApprovalRequestError as error:
            return _request_error(error)
        approval.refresh_from_db()
        return Response({**approval_json(approval, request.user), **result})


class ApprovalVersionEndpoint(_ApprovalView):
    """
    GET lists the versions (oldest first) or, with a number, one version with its own workflow, decisions and
    requests for corrections. POST ``{"document_version_id"}`` sends a version of the work item's document for
    approval as the next version.
    """

    @allow_permission(ALL_ROLES)
    def get(self, request, slug, project_id, issue_id, number=None):
        approval, error = self._load(request, slug, project_id, issue_id)
        if error:
            return error
        versions = ApprovalVersion.objects.filter(approval=approval).select_related("document_version")
        latest = versions.filter(withdrawn_at__isnull=True).order_by("-number").first()
        latest_number = latest.number if latest else None
        if number is None:
            return Response(
                [
                    version_json(version, latest_number, approval=approval, user=request.user)
                    for version in versions.order_by("number")
                ]
            )
        version = versions.filter(number=number).first()
        if version is None:
            return _error("Version not found.", "not_found", status.HTTP_404_NOT_FOUND)
        return Response(version_json(version, latest_number, detail=True, approval=approval, user=request.user))

    @allow_permission(ALL_ROLES)
    def post(self, request, slug, project_id, issue_id, number=None):
        approval, error = self._load(request, slug, project_id, issue_id)
        if error:
            return error
        denied = self._denied_configure(approval, request.user)
        if denied:
            return denied
        data = request.data if isinstance(request.data, dict) else {}
        document_version = (
            DocumentVersion.objects.select_related("document")
            .filter(project_id=project_id, pk=data.get("document_version_id"))
            .first()
            if data.get("document_version_id")
            else None
        )
        if document_version is None:
            return _error("Document version not found.", "document_version_missing", status.HTTP_404_NOT_FOUND)
        try:
            with transaction.atomic():
                version = add_version(approval, document_version, request.user)
        except ApprovalRequestError as error:
            return _request_error(error)
        return Response(version_json(version, version.number, detail=True), status=status.HTTP_201_CREATED)


class ApprovalStepApproveEndpoint(_ApprovalView):
    """POST ``{"version"?}``: approve a step on the latest version. Answers the acceptance."""

    @allow_permission(ALL_ROLES)
    def post(self, request, slug, project_id, issue_id, step_id):
        approval, error = self._load(request, slug, project_id, issue_id)
        if error:
            return error
        step = ApprovalStep.objects.filter(approval=approval, pk=step_id).first()
        if step is None:
            return _error("Step not found.", "not_found", status.HTTP_404_NOT_FOUND)
        data = request.data if isinstance(request.data, dict) else {}
        version_number = data.get("version")
        if version_number is not None and not str(version_number).isdigit():
            return _error("version must be a version number.", "invalid_version")
        try:
            with transaction.atomic():
                approve_step(approval, step, request.user, version_number=version_number)
        except ApprovalRequestError as error:
            return _request_error(error)
        approval.refresh_from_db()
        return Response(approval_json(approval, request.user))


class ApprovalCorrectionsEndpoint(_ApprovalView):
    """POST ``{"comment"}``: request corrections on the latest version. Answers the acceptance."""

    @allow_permission(ALL_ROLES)
    def post(self, request, slug, project_id, issue_id):
        approval, error = self._load(request, slug, project_id, issue_id)
        if error:
            return error
        data = request.data if isinstance(request.data, dict) else {}
        try:
            with transaction.atomic():
                request_corrections(approval, request.user, data.get("comment"))
        except ApprovalRequestError as error:
            return _request_error(error)
        approval.refresh_from_db()
        return Response(approval_json(approval, request.user))


class ApprovalEventsEndpoint(_ApprovalView):
    """GET: the history of the acceptance, newest first."""

    @allow_permission(ALL_ROLES)
    def get(self, request, slug, project_id, issue_id):
        approval, error = self._load(request, slug, project_id, issue_id)
        if error:
            return error
        events = ApprovalEvent.objects.filter(approval=approval).select_related("version").order_by("-created_at")
        return Response(
            [
                {
                    "id": str(event.id),
                    "verb": event.verb,
                    "actor": _id(event.actor_id),
                    "version": event.version.number if event.version else None,
                    "payload": event.payload,
                    "created_at": event.created_at,
                }
                for event in events
            ]
        )
