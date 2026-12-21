# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from django.urls import path

from plane.app.views import (
    ApprovalApproverSuggestionsEndpoint,
    ApprovalCorrectionAnswersEndpoint,
    ApprovalCorrectionsEndpoint,
    ApprovalEndpoint,
    ApprovalEventsEndpoint,
    ApprovalStepApproveEndpoint,
    ApprovalStepDelegateEndpoint,
    ApprovalStepDelegatesEndpoint,
    ApprovalVersionEndpoint,
    ApprovalVersionDeleteEndpoint,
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
    # C8a: approvers suggested from RACI, delegation of a step
    path(
        f"{APPROVAL}/approver-suggestions/",
        ApprovalApproverSuggestionsEndpoint.as_view(),
        name="issue-approval-approver-suggestions",
    ),
    path(
        f"{APPROVAL}/steps/<uuid:step_id>/delegates/",
        ApprovalStepDelegatesEndpoint.as_view(),
        name="issue-approval-step-delegates",
    ),
    path(
        f"{APPROVAL}/steps/<uuid:step_id>/delegate/",
        ApprovalStepDelegateEndpoint.as_view(),
        name="issue-approval-step-delegate",
    ),
    # C8b: withdrawal of a version sent by mistake, and the owner's answers to a request for corrections
    path(
        f"{APPROVAL}/versions/<int:number>/withdraw/",
        ApprovalVersionWithdrawEndpoint.as_view(),
        name="issue-approval-version-withdraw",
    ),
    # C8d: removal of the file of a version
    path(
        f"{APPROVAL}/versions/<int:number>/delete/",
        ApprovalVersionDeleteEndpoint.as_view(),
        name="issue-approval-version-delete",
    ),
    path(
        f"{APPROVAL}/corrections/<uuid:correction_id>/answers/",
        ApprovalCorrectionAnswersEndpoint.as_view(),
        name="issue-approval-correction-answers",
    ),
    path(f"{APPROVAL}/events/", ApprovalEventsEndpoint.as_view(), name="issue-approval-events"),
]
