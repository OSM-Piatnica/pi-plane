/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import useSWR from "swr";
import type { TApproverSuggestion } from "@plane/types";
// hooks
import { useApproval } from "@/hooks/store/use-approval";

/**
 * The people suggested as approvers from the RACI approver departments of the work item (roadmap step C8a), read when
 * the workflow editor opens. A failure leaves the editor without suggestions: they are a convenience.
 */
export const useApproverSuggestions = (workspaceSlug: string, projectId: string, issueId: string) => {
  const store = useApproval();
  const { data } = useSWR(
    `ACCEPTANCE_APPROVER_SUGGESTIONS_${workspaceSlug}_${projectId}_${issueId}`,
    () => store.fetchApproverSuggestions(workspaceSlug, projectId, issueId),
    { revalidateOnFocus: false, shouldRetryOnError: false }
  );
  const people: TApproverSuggestion[] = data?.people ?? [];
  return people;
};
