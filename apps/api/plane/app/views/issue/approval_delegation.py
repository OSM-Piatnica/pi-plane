# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""
Approvers suggested from RACI and delegation of a step (roadmap step C8a), under ``.../issues/<issue_id>/approval/``.
See ``docs/acceptance.md``.

* ``GET approver-suggestions/``: the people of the departments with the RACI role approver on the work item (or its
  parent) who may approve a step, for the workflow editor. Owners and project admins only, like the editor itself.
* ``GET steps/<step_id>/delegates/``: who the caller may hand the step to.
* ``POST steps/<step_id>/delegate/`` ``{"approver_id"}``: hand the step over. Answers the acceptance.
"""

# Django imports
from django.db import transaction

# Third party imports
from rest_framework import status
from rest_framework.response import Response

# Module imports
from .approval import ALL_ROLES, _ApprovalView, _error, _request_error, approval_json
from plane.app.permissions import allow_permission
from plane.db.models import ApprovalStep
from plane.utils.approval.delegation import delegation_candidates, delegate_step
from plane.utils.approval.service import ApprovalRequestError, current_steps
from plane.utils.approval.suggestions import approver_suggestions


class ApprovalApproverSuggestionsEndpoint(_ApprovalView):
    """GET: the suggested approvers (see ``plane.utils.approval.suggestions``). Nothing is applied."""

    @allow_permission(ALL_ROLES)
    def get(self, request, slug, project_id, issue_id):
        approval, error = self._load(request, slug, project_id, issue_id)
        if error:
            return error
        denied = self._denied_configure(approval, request.user)
        if denied:
            return denied
        approvers = [str(step.approver_id) for step in current_steps(approval) if step.approver_id]
        return Response(approver_suggestions(approval, approvers))


class _StepView(_ApprovalView):
    def _load_step(self, request, slug, project_id, issue_id, step_id):
        """(approval, step, error)"""
        approval, error = self._load(request, slug, project_id, issue_id)
        if error:
            return None, None, error
        step = ApprovalStep.objects.filter(approval=approval, pk=step_id).first()
        if step is None:
            return None, None, _error("Step not found.", "not_found", status.HTTP_404_NOT_FOUND)
        return approval, step, None


class ApprovalStepDelegatesEndpoint(_StepView):
    """GET: ``{"candidates": [{"id", "department_id"}]}``, empty when the caller may not delegate the step."""

    @allow_permission(ALL_ROLES)
    def get(self, request, slug, project_id, issue_id, step_id):
        approval, step, error = self._load_step(request, slug, project_id, issue_id, step_id)
        if error:
            return error
        return Response({"candidates": delegation_candidates(approval, step, request.user)})


class ApprovalStepDelegateEndpoint(_StepView):
    """POST ``{"approver_id"}``: hand a step to another approver. Answers the acceptance."""

    @allow_permission(ALL_ROLES)
    def post(self, request, slug, project_id, issue_id, step_id):
        approval, step, error = self._load_step(request, slug, project_id, issue_id, step_id)
        if error:
            return error
        data = request.data if isinstance(request.data, dict) else {}
        try:
            with transaction.atomic():
                delegate_step(approval, step, data.get("approver_id"), request.user)
        except ApprovalRequestError as error:
            return _request_error(error)
        approval.refresh_from_db()
        return Response(approval_json(approval, request.user))
