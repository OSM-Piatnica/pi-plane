/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { API_BASE_URL } from "@plane/constants";
import type { TLiteApproval, TLiteBoardIssue } from "@plane/types";
import { APIService } from "@/services/api.service";

/** Query parameters of the workspace work item list that the Lite board uses */
export type TLiteBoardQuery = {
  assignees: string;
  state_group: string;
  completed_at?: string;
  order_by?: string;
  per_page: number;
};

/**
 * The calls of the Lite board and quick add (`docs/lite.md`). All of them are existing endpoints of the Projects
 * app: the workspace work item list, work item create and update, and work item relations.
 */
export class LiteService extends APIService {
  constructor() {
    super(API_BASE_URL);
  }

  private async unwrap<T>(call: Promise<{ data: T }>): Promise<T> {
    try {
      const response = await call;
      return response?.data;
    } catch (error) {
      throw (error as { response?: { data?: unknown } })?.response?.data;
    }
  }

  /** One page of the workspace work item list, across the person's projects */
  async listBoardIssues(
    workspaceSlug: string,
    query: TLiteBoardQuery
  ): Promise<{ results: TLiteBoardIssue[]; total_count: number }> {
    return this.unwrap(
      this.get(`/api/workspaces/${workspaceSlug}/issues/`, {
        params: { ...query, cursor: `${query.per_page}:0:0` },
      })
    );
  }

  async createIssue(
    workspaceSlug: string,
    projectId: string,
    data: { name: string; target_date: string | null; assignee_ids: string[] }
  ): Promise<{ id: string; sequence_id: number; state_id: string }> {
    return this.unwrap(this.post(`/api/workspaces/${workspaceSlug}/projects/${projectId}/issues/`, data));
  }

  async updateIssueState(workspaceSlug: string, projectId: string, issueId: string, stateId: string): Promise<void> {
    await this.unwrap(
      this.patch(`/api/workspaces/${workspaceSlug}/projects/${projectId}/issues/${issueId}/`, { state_id: stateId })
    );
  }

  /** `issueId` gets a "blocked by" relation to `blockedById` */
  async addBlockedBy(workspaceSlug: string, projectId: string, issueId: string, blockedById: string): Promise<void> {
    await this.unwrap(
      this.post(`/api/workspaces/${workspaceSlug}/projects/${projectId}/issues/${issueId}/issue-relation/`, {
        relation_type: "blocked_by",
        issues: [blockedById],
      })
    );
  }

  /** The acceptance of the work item `approvalIssueId` (the parent of a review work item) */
  async getApproval(workspaceSlug: string, projectId: string, approvalIssueId: string): Promise<TLiteApproval> {
    return this.unwrap(this.get(`${this.approvalPath(workspaceSlug, projectId, approvalIssueId)}/`));
  }

  /** Approves a step on the latest version; only its approver may */
  async approveStep(workspaceSlug: string, projectId: string, approvalIssueId: string, stepId: string): Promise<void> {
    await this.unwrap(
      this.post(`${this.approvalPath(workspaceSlug, projectId, approvalIssueId)}/steps/${stepId}/approve/`, {})
    );
  }

  async requestCorrections(
    workspaceSlug: string,
    projectId: string,
    approvalIssueId: string,
    comment: string
  ): Promise<void> {
    await this.unwrap(
      this.post(`${this.approvalPath(workspaceSlug, projectId, approvalIssueId)}/request-corrections/`, { comment })
    );
  }

  private approvalPath(workspaceSlug: string, projectId: string, approvalIssueId: string): string {
    return `/api/workspaces/${workspaceSlug}/projects/${projectId}/issues/${approvalIssueId}/approval`;
  }
}
