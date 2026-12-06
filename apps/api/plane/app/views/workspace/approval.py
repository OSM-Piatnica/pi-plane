# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The workspace list of acceptances for the Approvals app (roadmap step C6), see ``docs/approvals-app.md``."""

# Third party imports
from rest_framework import status
from rest_framework.response import Response

# Module imports
from .. import BaseAPIView
from plane.app.permissions import ROLE, allow_permission
from plane.db.models import Workspace
from plane.utils.approval.listing import (
    STAGE_ORDER,
    ListingError,
    apply_filters,
    clamp_limit,
    clamp_offset,
    order,
    owned_q,
    parse_filters,
    present,
    section_counts,
    stage_counts,
    visible_approvals,
)
from plane.utils.focus import today_for
from plane.utils.workspace_features import is_workspace_feature_enabled


class WorkspaceApprovalListEndpoint(BaseAPIView):
    """
    GET lists the acceptances the person may see in the workspace, for the cards, the list and the board of the
    Approvals app (``plane.utils.approval.listing``):

        {"count": 12, "limit": 50, "offset": 0, "today": "2027-06-07", "stages": [...],
         "section_counts": {"all": 30, "waiting": 3, "owned": 5},
         "stage_counts": {"preparation": 2, "in_approval": 7, "corrections_requested": 1, "approved": 2},
         "results": [{"id", "issue_id", "project_id", "project_identifier", "sequence_id", "name", "status",
                      "due_date", "owner_ids", "current_version", "version_count", "document", "steps",
                      "step_count", "approved_step_count", "my_available_step_ids", ...}]}

    ``?section=`` is ``all`` (default), ``waiting`` (a step of mine can be approved now) or ``owned``; ``stage``
    (comma separated), ``owner``, ``approver``, ``project``, ``due_from``, ``due_to``, ``overdue``, ``search`` and
    ``order_by`` (``due``, ``-updated``, ``name``) narrow it. ``count`` is the number of acceptances that match;
    ``stage_counts`` ignores the ``stage`` filter, so a board can show every column; ``section_counts`` ignores all
    filters. ``limit`` (50, at most 200) and ``offset`` page the list. It answers only while a workspace admin has
    switched the Approvals feature on (``docs/workspace-features.md``).
    """

    @allow_permission([ROLE.ADMIN, ROLE.MEMBER, ROLE.GUEST], level="WORKSPACE")
    def get(self, request, slug):
        workspace = Workspace.objects.get(slug=slug)
        if not is_workspace_feature_enabled(workspace, "approvals"):
            return Response(
                {"error": "Approvals are switched off in this workspace.", "error_code": "approvals_switched_off"},
                status=status.HTTP_403_FORBIDDEN,
            )
        try:
            filters = parse_filters(request.GET)
        except ListingError as error:
            return Response({"error": error.message, "error_code": error.code}, status=status.HTTP_400_BAD_REQUEST)

        user = request.user
        today = today_for(user)
        limit, offset = clamp_limit(request.GET.get("limit")), clamp_offset(request.GET.get("offset"))
        owned = owned_q(user, workspace.id)

        visible = visible_approvals(user, workspace)
        matching = apply_filters(visible, user, owned, filters, today)
        # the board shows every column, so its counts leave the stage filter out
        without_stage = apply_filters(visible, user, owned, filters, today, with_stage=False)

        return Response(
            {
                "count": matching.count(),
                "limit": limit,
                "offset": offset,
                "today": today,
                "stages": list(STAGE_ORDER),
                "section_counts": section_counts(user, owned, visible),
                "stage_counts": stage_counts(without_stage),
                "results": present(order(matching, filters["order_by"]), user, offset, limit),
            },
            status=status.HTTP_200_OK,
        )
