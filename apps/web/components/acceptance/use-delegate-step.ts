/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import useSWR from "swr";
// plane imports
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
// helpers
import { getApprovalErrorMessage } from "@/helpers/approval-error";
// hooks
import { useApproval } from "@/hooks/store/use-approval";
import { useIssueDetail } from "@/hooks/store/use-issue-detail";

type TParams = {
  workspaceSlug: string;
  projectId: string;
  issueId: string;
  stepId: string;
  onDone: () => void;
};

/** Who the person may hand a step to, and handing it over (roadmap step C8a). */
export const useDelegateStep = (params: TParams) => {
  const { workspaceSlug, projectId, issueId, stepId, onDone } = params;
  const { t } = useTranslation();
  const store = useApproval();
  const { fetchIssue, fetchActivities } = useIssueDetail();
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState<string | undefined>(undefined);

  const { data: candidates, error: loadError } = useSWR(
    `ACCEPTANCE_DELEGATES_${workspaceSlug}_${projectId}_${issueId}_${stepId}`,
    () => store.fetchDelegates(workspaceSlug, projectId, issueId, stepId),
    { revalidateOnFocus: false, shouldRetryOnError: false }
  );

  const delegate = async (approverId: string) => {
    setIsSaving(true);
    setError(undefined);
    try {
      await store.delegateStep(workspaceSlug, projectId, issueId, stepId, approverId);
      setToast({ type: "success", title: t("toast.success"), message: t("approval.toasts.delegated") });
      // the acceptance's activity has the new line
      void Promise.allSettled([
        fetchIssue(workspaceSlug, projectId, issueId),
        fetchActivities(workspaceSlug, projectId, issueId, "mutate"),
      ]);
      onDone();
    } catch (failure) {
      setError(getApprovalErrorMessage(failure, t("approval.toasts.delegate_failed"), t));
      // someone may have decided the step, or changed the workflow, meanwhile
      void store.fetchApproval(workspaceSlug, projectId, issueId).catch(() => undefined);
    } finally {
      setIsSaving(false);
    }
  };

  const loadErrorText = loadError
    ? getApprovalErrorMessage(loadError, t("approval.toasts.delegate_failed"), t)
    : undefined;
  return { candidates, loadErrorText, isSaving, error, delegate };
};
