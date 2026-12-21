/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

// plane imports
import { API_BASE_URL } from "@plane/constants";
import type {
  TApproval,
  TApprovalAnswerPayload,
  TApprovalCorrectionRequest,
  TApprovalListResponse,
  TApprovalEvent,
  TApproverSuggestions,
  TDelegationCandidate,
  TApprovalStepPayload,
  TApprovalVersionDetail,
  TApprovalVersionSummary,
  TApprovalWorkflowResult,
} from "@plane/types";
// services
import { APIService } from "@/services/api.service";

/** The acceptance of a work item of kind approval (C1, docs/acceptance.md). Errors are `{error, error_code}`. */
export class ApprovalService extends APIService {
  constructor() {
    super(API_BASE_URL);
  }

  private url(workspaceSlug: string, projectId: string, issueId: string, suffix = ""): string {
    return `/api/workspaces/${workspaceSlug}/projects/${projectId}/issues/${issueId}/approval/${suffix}`;
  }

  async retrieve(workspaceSlug: string, projectId: string, issueId: string): Promise<TApproval> {
    return this.get(this.url(workspaceSlug, projectId, issueId))
      .then((response) => response?.data)
      .catch((error) => {
        throw error?.response?.data;
      });
  }

  async replaceWorkflow(
    workspaceSlug: string,
    projectId: string,
    issueId: string,
    steps: TApprovalStepPayload[]
  ): Promise<TApprovalWorkflowResult> {
    return this.put(this.url(workspaceSlug, projectId, issueId, "workflow/"), { steps })
      .then((response) => response?.data)
      .catch((error) => {
        throw error?.response?.data;
      });
  }

  async listVersions(workspaceSlug: string, projectId: string, issueId: string): Promise<TApprovalVersionSummary[]> {
    return this.get(this.url(workspaceSlug, projectId, issueId, "versions/"))
      .then((response) => response?.data)
      .catch((error) => {
        throw error?.response?.data;
      });
  }

  async retrieveVersion(
    workspaceSlug: string,
    projectId: string,
    issueId: string,
    number: number
  ): Promise<TApprovalVersionDetail> {
    return this.get(this.url(workspaceSlug, projectId, issueId, `versions/${number}/`))
      .then((response) => response?.data)
      .catch((error) => {
        throw error?.response?.data;
      });
  }

  async addVersion(
    workspaceSlug: string,
    projectId: string,
    issueId: string,
    documentVersionId: string
  ): Promise<TApprovalVersionDetail> {
    return this.post(this.url(workspaceSlug, projectId, issueId, "versions/"), {
      document_version_id: documentVersionId,
    })
      .then((response) => response?.data)
      .catch((error) => {
        throw error?.response?.data;
      });
  }

  async approveStep(
    workspaceSlug: string,
    projectId: string,
    issueId: string,
    stepId: string,
    version?: number
  ): Promise<TApproval> {
    return this.post(
      this.url(workspaceSlug, projectId, issueId, `steps/${stepId}/approve/`),
      version ? { version } : {}
    )
      .then((response) => response?.data)
      .catch((error) => {
        throw error?.response?.data;
      });
  }

  async requestCorrections(
    workspaceSlug: string,
    projectId: string,
    issueId: string,
    comment: string
  ): Promise<TApproval> {
    return this.post(this.url(workspaceSlug, projectId, issueId, "request-corrections/"), { comment })
      .then((response) => response?.data)
      .catch((error) => {
        throw error?.response?.data;
      });
  }

  async listEvents(workspaceSlug: string, projectId: string, issueId: string): Promise<TApprovalEvent[]> {
    return this.get(this.url(workspaceSlug, projectId, issueId, "events/"))
      .then((response) => response?.data)
      .catch((error) => {
        throw error?.response?.data;
      });
  }

  /** C8a: the people of the RACI approver departments who may approve a step (owners and project admins only). */
  async approverSuggestions(workspaceSlug: string, projectId: string, issueId: string): Promise<TApproverSuggestions> {
    return this.get(this.url(workspaceSlug, projectId, issueId, "approver-suggestions/"))
      .then((response) => response?.data)
      .catch((error) => {
        throw error?.response?.data;
      });
  }

  /** C8b: withdraw the latest version while nobody has decided on it. Answers the acceptance. */
  async withdrawVersion(workspaceSlug: string, projectId: string, issueId: string, number: number): Promise<TApproval> {
    return this.post(this.url(workspaceSlug, projectId, issueId, `versions/${number}/withdraw/`), {})
      .then((response) => response?.data)
      .catch((error) => {
        throw error?.response?.data;
      });
  }

  /**
   * C8d: remove the file of a version for good. Answers the acceptance and `remote_file_remains` (SharePoint kept the
   * bytes of the current version of a file that has other versions).
   */
  async deleteVersion(
    workspaceSlug: string,
    projectId: string,
    issueId: string,
    number: number,
    reason: string
  ): Promise<TApproval & { remote_file_remains: boolean }> {
    return this.post(this.url(workspaceSlug, projectId, issueId, `versions/${number}/delete/`), { reason })
      .then((response) => response?.data)
      .catch((error) => {
        throw error?.response?.data;
      });
  }

  /** C8a: who the caller may hand a step to. */
  async delegates(
    workspaceSlug: string,
    projectId: string,
    issueId: string,
    stepId: string
  ): Promise<{ candidates: TDelegationCandidate[] }> {
    return this.get(this.url(workspaceSlug, projectId, issueId, `steps/${stepId}/delegates/`))
      .then((response) => response?.data)
      .catch((error) => {
        throw error?.response?.data;
      });
  }

  /** C8a: hand a step to another approver. Answers the acceptance. */
  async delegateStep(
    workspaceSlug: string,
    projectId: string,
    issueId: string,
    stepId: string,
    approverId: string
  ): Promise<TApproval> {
    return this.post(this.url(workspaceSlug, projectId, issueId, `steps/${stepId}/delegate/`), {
      approver_id: approverId,
    })
      .then((response) => response?.data)
      .catch((error) => {
        throw error?.response?.data;
      });
  }

  /** C8b: the owner's answers to the items of a request for corrections. Answers the request with its items. */
  async answerCorrections(
    workspaceSlug: string,
    projectId: string,
    issueId: string,
    correctionId: string,
    answers: TApprovalAnswerPayload[]
  ): Promise<TApprovalCorrectionRequest> {
    return this.post(this.url(workspaceSlug, projectId, issueId, `corrections/${correctionId}/answers/`), { answers })
      .then((response) => response?.data)
      .catch((error) => {
        throw error?.response?.data;
      });
  }

  /** The acceptances the person may see in the workspace, one page (C6, `docs/approvals-app.md`) */
  async listWorkspace(workspaceSlug: string, params: Record<string, string | number>): Promise<TApprovalListResponse> {
    return this.get(`/api/workspaces/${workspaceSlug}/approvals/`, { params })
      .then((response) => response?.data)
      .catch((error) => {
        throw error?.response?.data;
      });
  }
}
