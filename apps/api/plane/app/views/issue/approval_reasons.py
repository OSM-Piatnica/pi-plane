# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""
Extensions of the acceptance from SPEC-05 (roadmap step C8b), under ``.../issues/<issue_id>/approval/``: the owner's
answers to the items of a request for corrections, and withdrawal of a version sent by mistake. Both are for the owners
of the acceptance and project admins; see ``docs/acceptance.md``.
"""

# Django imports
from django.db import transaction

# Third party imports
from rest_framework.response import Response

# Module imports
from .approval import ALL_ROLES, _ApprovalView, _request_error, approval_json
from plane.app.permissions import allow_permission
from plane.utils.approval.reasons import answer_corrections, correction_json
from plane.utils.approval.service import ApprovalRequestError
from plane.utils.approval.removal import remove_version_file
from plane.utils.approval.withdrawal import withdraw_version


class ApprovalCorrectionAnswersEndpoint(_ApprovalView):
    """
    POST ``{"answers": [{"annotation_id"?, "outcome": "fixed" | "explained", "text"?}]}``: answer the items of a request
    for corrections made on the version before the latest one (no ``annotation_id``: the request's own reason).
    Answers the request with its items.
    """

    @allow_permission(ALL_ROLES)
    def post(self, request, slug, project_id, issue_id, correction_id):
        approval, error = self._load(request, slug, project_id, issue_id)
        if error:
            return error
        data = request.data if isinstance(request.data, dict) else {}
        try:
            with transaction.atomic():
                correction = answer_corrections(approval, correction_id, request.user, data.get("answers"))
        except ApprovalRequestError as error:
            return _request_error(error)
        correction.refresh_from_db()
        return Response(correction_json(correction))


class ApprovalVersionWithdrawEndpoint(_ApprovalView):
    """POST: withdraw the latest version while nobody has decided on it. Answers the acceptance."""

    @allow_permission(ALL_ROLES)
    def post(self, request, slug, project_id, issue_id, number):
        approval, error = self._load(request, slug, project_id, issue_id)
        if error:
            return error
        try:
            with transaction.atomic():
                withdraw_version(approval, request.user, number=number)
        except ApprovalRequestError as error:
            return _request_error(error)
        approval.refresh_from_db()
        return Response(approval_json(approval, request.user))


class ApprovalVersionDeleteEndpoint(_ApprovalView):
    """
    POST ``{"reason"?}``: remove the file of a version for good (C8d). Whoever added the version, a project admin or a
    workspace admin may while nobody has decided on it; after that only the admins, with a ``reason``. Answers the
    acceptance with ``remote_file_remains`` (SharePoint kept the bytes of the current version of a file).
    """

    @allow_permission(ALL_ROLES)
    def post(self, request, slug, project_id, issue_id, number):
        approval, error = self._load(request, slug, project_id, issue_id)
        if error:
            return error
        data = request.data if isinstance(request.data, dict) else {}
        try:
            with transaction.atomic():
                _version, remote_remains = remove_version_file(approval, request.user, number, data.get("reason"))
        except ApprovalRequestError as error:
            return _request_error(error)
        approval.refresh_from_db()
        return Response({**approval_json(approval, request.user), "remote_file_remains": remote_remains})
