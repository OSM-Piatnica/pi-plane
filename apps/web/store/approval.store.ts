/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { action, makeObservable, observable, runInAction } from "mobx";
import type {
  TApproval,
  TApprovalAnswerPayload,
  TApprovalCorrectionRequest,
  TApprovalEvent,
  TApproverSuggestions,
  TDelegationCandidate,
  TApprovalStepPayload,
  TApprovalVersionDetail,
  TApprovalVersionSummary,
  TApprovalWorkflowResult,
} from "@plane/types";
import { ApprovalService } from "@/services/approval.service";

type TApprovalApi = Pick<
  ApprovalService,
  | "retrieve"
  | "replaceWorkflow"
  | "listVersions"
  | "retrieveVersion"
  | "addVersion"
  | "approveStep"
  | "requestCorrections"
  | "listEvents"
  | "approverSuggestions"
  | "delegates"
  | "delegateStep"
  | "withdrawVersion"
  | "deleteVersion"
  | "answerCorrections"
>;

export interface IApprovalStore {
  /** The acceptance of a work item (`issueId`), once fetched. */
  approvalByIssue: Record<string, TApproval | undefined>;
  /** The versions of an acceptance, oldest first, once fetched. */
  versionsByIssue: Record<string, TApprovalVersionSummary[] | undefined>;
  /** One version with its own workflow and decisions, by `issueId:number`. */
  versionDetails: Record<string, TApprovalVersionDetail | undefined>;
  /** The history of an acceptance, newest first. */
  eventsByIssue: Record<string, TApprovalEvent[] | undefined>;
  /** Counts the times an acceptance was replaced or read again, so what is derived from it elsewhere can be read again. */
  revision: number;
  getApproval: (issueId: string) => TApproval | undefined;
  getVersions: (issueId: string) => TApprovalVersionSummary[] | undefined;
  getVersionDetail: (issueId: string, number: number) => TApprovalVersionDetail | undefined;
  getEvents: (issueId: string) => TApprovalEvent[] | undefined;
  fetchApproval: (workspaceSlug: string, projectId: string, issueId: string) => Promise<TApproval>;
  fetchVersions: (workspaceSlug: string, projectId: string, issueId: string) => Promise<TApprovalVersionSummary[]>;
  fetchVersionDetail: (
    workspaceSlug: string,
    projectId: string,
    issueId: string,
    number: number
  ) => Promise<TApprovalVersionDetail>;
  fetchEvents: (workspaceSlug: string, projectId: string, issueId: string) => Promise<TApprovalEvent[]>;
  replaceWorkflow: (
    workspaceSlug: string,
    projectId: string,
    issueId: string,
    steps: TApprovalStepPayload[]
  ) => Promise<TApprovalWorkflowResult>;
  approveStep: (workspaceSlug: string, projectId: string, issueId: string, stepId: string) => Promise<TApproval>;
  requestCorrections: (
    workspaceSlug: string,
    projectId: string,
    issueId: string,
    comment: string
  ) => Promise<TApproval>;
  addVersion: (
    workspaceSlug: string,
    projectId: string,
    issueId: string,
    documentVersionId: string
  ) => Promise<TApprovalVersionDetail>;
  /** C8a: suggested approvers from the RACI approver departments (read each time, not kept). */
  fetchApproverSuggestions: (
    workspaceSlug: string,
    projectId: string,
    issueId: string
  ) => Promise<TApproverSuggestions>;
  /** C8a: who the person may hand a step to (read each time, not kept). */
  fetchDelegates: (
    workspaceSlug: string,
    projectId: string,
    issueId: string,
    stepId: string
  ) => Promise<TDelegationCandidate[]>;
  delegateStep: (
    workspaceSlug: string,
    projectId: string,
    issueId: string,
    stepId: string,
    approverId: string
  ) => Promise<TApproval>;
  withdrawVersion: (workspaceSlug: string, projectId: string, issueId: string, number: number) => Promise<TApproval>;
  /** C8d: remove the file of a version for good; `remoteFileRemains` when SharePoint kept the bytes. */
  deleteVersion: (
    workspaceSlug: string,
    projectId: string,
    issueId: string,
    number: number,
    reason: string
  ) => Promise<{ approval: TApproval; remoteFileRemains: boolean }>;
  answerCorrections: (
    workspaceSlug: string,
    projectId: string,
    issueId: string,
    correctionId: string,
    answers: TApprovalAnswerPayload[]
  ) => Promise<TApprovalCorrectionRequest>;
}

export const approvalVersionKey = (issueId: string, number: number) => `${issueId}:${number}`;

/**
 * Acceptances of work items (C1, docs/acceptance.md). The server is the source of truth: every change answers the
 * acceptance as it is now and replaces what is held. Versions, their details and the history are dropped after a
 * change, since each of them may have moved, and fetched again by whoever shows them.
 */
export class ApprovalStore implements IApprovalStore {
  approvalByIssue: Record<string, TApproval | undefined> = {};
  versionsByIssue: Record<string, TApprovalVersionSummary[] | undefined> = {};
  versionDetails: Record<string, TApprovalVersionDetail | undefined> = {};
  eventsByIssue: Record<string, TApprovalEvent[] | undefined> = {};
  revision = 0;

  service: TApprovalApi;

  constructor(service: TApprovalApi = new ApprovalService()) {
    this.service = service;
    makeObservable(this, {
      approvalByIssue: observable,
      versionsByIssue: observable,
      versionDetails: observable,
      eventsByIssue: observable,
      revision: observable,
      fetchApproval: action,
      fetchVersions: action,
      fetchVersionDetail: action,
      fetchEvents: action,
      replaceWorkflow: action,
      approveStep: action,
      requestCorrections: action,
      addVersion: action,
      delegateStep: action,
      withdrawVersion: action,
      deleteVersion: action,
      answerCorrections: action,
    });
  }

  getApproval = (issueId: string) => this.approvalByIssue[issueId];
  getVersions = (issueId: string) => this.versionsByIssue[issueId];
  getVersionDetail = (issueId: string, number: number) => this.versionDetails[approvalVersionKey(issueId, number)];
  getEvents = (issueId: string) => this.eventsByIssue[issueId];

  private invalidate(issueId: string) {
    this.versionsByIssue[issueId] = undefined;
    this.eventsByIssue[issueId] = undefined;
    for (const key of Object.keys(this.versionDetails)) {
      if (key.startsWith(`${issueId}:`)) this.versionDetails[key] = undefined;
    }
  }

  private setApproval(issueId: string, approval: TApproval) {
    this.approvalByIssue[issueId] = approval;
    this.revision += 1;
    this.invalidate(issueId);
  }

  fetchApproval = async (workspaceSlug: string, projectId: string, issueId: string) => {
    const approval = await this.service.retrieve(workspaceSlug, projectId, issueId);
    runInAction(() => {
      const before = this.approvalByIssue[issueId];
      this.approvalByIssue[issueId] = approval;
      // read anew: an edit of the work item (its owners) may have been what asked for it
      if (before) this.revision += 1;
      // a version was added or decided elsewhere: what was fetched about it is out of date
      if (before && (before.current_version !== approval.current_version || before.status !== approval.status)) {
        this.invalidate(issueId);
      }
    });
    return approval;
  };

  fetchVersions = async (workspaceSlug: string, projectId: string, issueId: string) => {
    const versions = await this.service.listVersions(workspaceSlug, projectId, issueId);
    runInAction(() => {
      this.versionsByIssue[issueId] = versions;
    });
    return versions;
  };

  fetchVersionDetail = async (workspaceSlug: string, projectId: string, issueId: string, number: number) => {
    const detail = await this.service.retrieveVersion(workspaceSlug, projectId, issueId, number);
    runInAction(() => {
      this.versionDetails[approvalVersionKey(issueId, number)] = detail;
    });
    return detail;
  };

  fetchEvents = async (workspaceSlug: string, projectId: string, issueId: string) => {
    const events = await this.service.listEvents(workspaceSlug, projectId, issueId);
    runInAction(() => {
      this.eventsByIssue[issueId] = events;
    });
    return events;
  };

  replaceWorkflow = async (
    workspaceSlug: string,
    projectId: string,
    issueId: string,
    steps: TApprovalStepPayload[]
  ) => {
    const result = await this.service.replaceWorkflow(workspaceSlug, projectId, issueId, steps);
    runInAction(() => {
      const { reset: _reset, changed: _changed, ...approval } = result;
      this.setApproval(issueId, approval);
    });
    return result;
  };

  approveStep = async (workspaceSlug: string, projectId: string, issueId: string, stepId: string) => {
    const approval = await this.service.approveStep(workspaceSlug, projectId, issueId, stepId);
    runInAction(() => this.setApproval(issueId, approval));
    return approval;
  };

  requestCorrections = async (workspaceSlug: string, projectId: string, issueId: string, comment: string) => {
    const approval = await this.service.requestCorrections(workspaceSlug, projectId, issueId, comment);
    runInAction(() => this.setApproval(issueId, approval));
    return approval;
  };

  addVersion = async (workspaceSlug: string, projectId: string, issueId: string, documentVersionId: string) => {
    const version = await this.service.addVersion(workspaceSlug, projectId, issueId, documentVersionId);
    // the acceptance changed with it (status, steps, document): read it again
    await this.fetchApproval(workspaceSlug, projectId, issueId);
    runInAction(() => this.invalidate(issueId));
    return version;
  };

  fetchApproverSuggestions = (workspaceSlug: string, projectId: string, issueId: string) =>
    this.service.approverSuggestions(workspaceSlug, projectId, issueId);

  fetchDelegates = async (workspaceSlug: string, projectId: string, issueId: string, stepId: string) => {
    const { candidates } = await this.service.delegates(workspaceSlug, projectId, issueId, stepId);
    return candidates;
  };

  delegateStep = async (
    workspaceSlug: string,
    projectId: string,
    issueId: string,
    stepId: string,
    approverId: string
  ) => {
    const approval = await this.service.delegateStep(workspaceSlug, projectId, issueId, stepId, approverId);
    runInAction(() => this.setApproval(issueId, approval));
    return approval;
  };

  withdrawVersion = async (workspaceSlug: string, projectId: string, issueId: string, number: number) => {
    const approval = await this.service.withdrawVersion(workspaceSlug, projectId, issueId, number);
    runInAction(() => this.setApproval(issueId, approval));
    return approval;
  };

  deleteVersion = async (workspaceSlug: string, projectId: string, issueId: string, number: number, reason: string) => {
    const { remote_file_remains: remoteFileRemains, ...approval } = await this.service.deleteVersion(
      workspaceSlug,
      projectId,
      issueId,
      number,
      reason
    );
    runInAction(() => this.setApproval(issueId, approval));
    // removing an older version changes neither the status nor the current version, so what the panel keys its
    // fetches on stays the same: read the list and the history again here
    await Promise.allSettled([
      this.fetchVersions(workspaceSlug, projectId, issueId),
      this.fetchEvents(workspaceSlug, projectId, issueId),
    ]);
    return { approval, remoteFileRemains };
  };

  answerCorrections = async (
    workspaceSlug: string,
    projectId: string,
    issueId: string,
    correctionId: string,
    answers: TApprovalAnswerPayload[]
  ) => {
    const correction = await this.service.answerCorrections(workspaceSlug, projectId, issueId, correctionId, answers);
    // the answers show next to the version, and in the history
    runInAction(() => this.invalidate(issueId));
    return correction;
  };
}
