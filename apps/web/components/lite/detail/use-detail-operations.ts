/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useMemo } from "react";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import type { TIssue } from "@plane/types";
import { getIssueApiErrorMessage } from "@/helpers/issue-api-error";
import { useIssueDetail } from "@/hooks/store/use-issue-detail";
import type { TIssueOperations } from "@/components/issues/issue-detail";

/**
 * The save operations of the Lite work item detail: the issue store's own `updateIssue`, with the same error toast
 * as the full detail. The store shows the notices of the date rules and opens the shift offers (the modals are
 * mounted by the Lite layout). Deleting and archiving are not offered in Lite.
 */
export const useLiteDetailOperations = (): TIssueOperations => {
  const { t } = useTranslation();
  const { fetchIssue, updateIssue } = useIssueDetail();

  return useMemo(
    () => ({
      fetch: async (workspaceSlug: string, projectId: string, issueId: string) => {
        try {
          await fetchIssue(workspaceSlug, projectId, issueId);
        } catch (error) {
          console.error("Error fetching the work item:", error);
        }
      },
      update: async (workspaceSlug: string, projectId: string, issueId: string, data: Partial<TIssue>) => {
        try {
          await updateIssue(workspaceSlug, projectId, issueId, data);
        } catch (error) {
          setToast({
            type: "error",
            title: t("common.error.label"),
            message: getIssueApiErrorMessage(error, t("entity.update.failed", { entity: t("issue.label") }), t),
          });
        }
      },
      remove: () => Promise.reject(new Error("Work items are not deleted from My tasks")),
    }),
    [fetchIssue, updateIssue, t]
  );
};
