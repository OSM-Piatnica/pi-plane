/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
// plane imports
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import type { TDocumentUploadResult } from "@plane/types";
import { draftToPayload } from "@plane/utils";
import type { TWorkflowDraftStep } from "@plane/utils";
// helpers
import { getApprovalErrorMessage } from "@/helpers/approval-error";
// hooks
import { useApproval } from "@/hooks/store/use-approval";
import { useIssueDetail } from "@/hooks/store/use-issue-detail";

type TParams = {
  workspaceSlug: string;
  projectId: string;
  issueId: string;
  /** The number of the current version, for the message of a workflow change that reset the approvals. */
  currentVersion: number | null | undefined;
  /** Reads the acceptance again: another person may have decided, or the conditions changed. */
  refresh: () => Promise<unknown>;
  onApproved: () => void;
  onVersionAdded: () => void;
  /** The latest version was withdrawn: the one shown may be gone. */
  onVersionWithdrawn: () => void;
  /** The file of a version was removed: the one shown may be that one. */
  onFileRemoved: () => void;
};

/** What a person does on an acceptance: approve a step, request corrections, add a version, change the workflow. */
export const useAcceptanceActions = (params: TParams) => {
  const {
    workspaceSlug,
    projectId,
    issueId,
    currentVersion,
    refresh,
    onApproved,
    onVersionAdded,
    onVersionWithdrawn,
    onFileRemoved,
  } = params;
  const { t } = useTranslation();
  const store = useApproval();
  const { fetchIssue, fetchActivities } = useIssueDetail();
  const [busyStepId, setBusyStepId] = useState<string | undefined>(undefined);

  const afterChange = async () => {
    // the work item moved with the acceptance: its state, and the steps' states, are the engine's
    await Promise.allSettled([
      fetchIssue(workspaceSlug, projectId, issueId),
      fetchActivities(workspaceSlug, projectId, issueId, "mutate"),
    ]);
  };

  const fail = (error: unknown, fallbackKey: string) =>
    setToast({
      type: "error",
      title: t("toast.error"),
      message: getApprovalErrorMessage(error, t(fallbackKey), t),
    });

  const approve = async (stepId: string) => {
    setBusyStepId(stepId);
    try {
      await store.approveStep(workspaceSlug, projectId, issueId, stepId);
      setToast({ type: "success", title: t("toast.success"), message: t("approval.toasts.approved") });
      onApproved();
      void afterChange();
    } catch (error) {
      fail(error, "approval.toasts.approve_failed");
      // another person may have decided, or the conditions changed: show what is true now
      void refresh();
    } finally {
      setBusyStepId(undefined);
    }
  };

  const requestCorrections = async (comment: string) => {
    try {
      await store.requestCorrections(workspaceSlug, projectId, issueId, comment);
      setToast({ type: "success", title: t("toast.success"), message: t("approval.toasts.corrections_requested") });
      void afterChange();
    } catch (error) {
      fail(error, "approval.toasts.corrections_failed");
      throw error;
    }
  };

  const addVersion = async (result: TDocumentUploadResult) => {
    try {
      await store.addVersion(workspaceSlug, projectId, issueId, result.version.id);
      onVersionAdded();
      setToast({ type: "success", title: t("toast.success"), message: t("approval.toasts.version_added") });
      void afterChange();
    } catch (error) {
      fail(error, "approval.toasts.version_failed");
    }
  };

  /** C8b: withdraw the latest version sent by mistake. A refusal is shown and thrown, so the dialog stays open. */
  const withdrawVersion = async (number: number) => {
    try {
      await store.withdrawVersion(workspaceSlug, projectId, issueId, number);
      onVersionWithdrawn();
      setToast({ type: "success", title: t("toast.success"), message: t("approval.toasts.withdrawn") });
      void afterChange();
    } catch (error) {
      fail(error, "approval.toasts.withdraw_failed");
      // somebody may have decided meanwhile: show what is true now
      void refresh();
      throw error;
    }
  };

  /**
   * C8d: remove the file of a version for good. A refusal is shown and thrown, so the dialog stays open. When the
   * storage kept the bytes (SharePoint, the current version of a file that has other versions) the person is told to
   * delete them there.
   */
  const deleteVersion = async (number: number, reason: string) => {
    try {
      const { remoteFileRemains } = await store.deleteVersion(workspaceSlug, projectId, issueId, number, reason);
      onFileRemoved();
      setToast(
        remoteFileRemains
          ? { type: "warning", title: t("warning"), message: t("approval.toasts.file_removed_remote") }
          : { type: "success", title: t("toast.success"), message: t("approval.toasts.file_removed") }
      );
      void afterChange();
    } catch (error) {
      fail(error, "approval.toasts.file_remove_failed");
      void refresh();
      throw error;
    }
  };

  const saveWorkflow = async (draft: TWorkflowDraftStep[]) => {
    const result = await store.replaceWorkflow(workspaceSlug, projectId, issueId, draftToPayload(draft));
    setToast({
      type: "success",
      title: t("toast.success"),
      message: result.reset
        ? t("approval.toasts.workflow_saved_reset", { number: currentVersion ?? "" })
        : t("approval.toasts.workflow_saved"),
    });
    void afterChange();
  };

  return { busyStepId, approve, requestCorrections, addVersion, withdrawVersion, deleteVersion, saveWorkflow };
};
