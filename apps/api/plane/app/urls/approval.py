# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from django.urls import path

from plane.app.views import (
    ApprovalCorrectionAnswersEndpoint,
    ApprovalCorrectionsEndpoint,
    ApprovalEndpoint,
    ApprovalEventsEndpoint,
    ApprovalStepApproveEndpoint,
    ApprovalVersionEndpoint,
    ApprovalVersionWithdrawEndpoint,
    ApprovalWorkflowEndpoint,
    WorkspaceApprovalListEndpoint,
)

# Acceptance of a work item of kind approval (C1, docs/acceptance.md)
APPROVAL = "workspaces/<str:slug>/projects/<uuid:project_id>/issues/<uuid:issue_id>/approval"

urlpatterns = [
    # The acceptances the person may see, for the Approvals app (C6, docs/approvals-app.md)
    path("workspaces/<str:slug>/approvals/", WorkspaceApprovalListEndpoint.as_view(), name="workspace-approvals"),
    path(f"{APPROVAL}/", ApprovalEndpoint.as_view(), name="issue-approval"),
    path(f"{APPROVAL}/workflow/", ApprovalWorkflowEndpoint.as_view(), name="issue-approval-workflow"),
    path(f"{APPROVAL}/versions/", ApprovalVersionEndpoint.as_view(), name="issue-approval-versions"),
    path(
        f"{APPROVAL}/versions/<int:number>/",
        ApprovalVersionEndpoint.as_view(),
        name="issue-approval-version",
    ),
    path(
        f"{APPROVAL}/steps/<uuid:step_id>/approve/",
        ApprovalStepApproveEndpoint.as_view(),
        name="issue-approval-step-approve",
    ),
    path(
        f"{APPROVAL}/request-corrections/",
        ApprovalCorrectionsEndpoint.as_view(),
        name="issue-approval-request-corrections",
    ),
    # C8b: withdrawal of a version sent by mistake, and the owner's answers to a request for corrections
    path(
        f"{APPROVAL}/versions/<int:number>/withdraw/",
        ApprovalVersionWithdrawEndpoint.as_view(),
        name="issue-approval-version-withdraw",
    ),
    path(
        f"{APPROVAL}/corrections/<uuid:correction_id>/answers/",
        ApprovalCorrectionAnswersEndpoint.as_view(),
        name="issue-approval-correction-answers",
    ),
    path(f"{APPROVAL}/events/", ApprovalEventsEndpoint.as_view(), name="issue-approval-events"),
]
