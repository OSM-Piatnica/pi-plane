/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import useSWR from "swr";
import type { TApproval, TIssueType } from "@plane/types";
import { getIssueTypeKind, isSystemManagedType } from "@plane/utils";
import { useApproval } from "@/hooks/store/use-approval";
import { useIssueDetail } from "@/hooks/store/use-issue-detail";
import { useWorkspaceIssueTypes } from "@/hooks/use-workspace-issue-types";

/** The type of a work item, from the workspace's types (shared with the work item type switcher through SWR). */
export const useWorkItemType = (workspaceSlug: string | undefined, issueId: string): TIssueType | undefined => {
  const {
    issue: { getIssueById },
  } = useIssueDetail();
  const { typeMap } = useWorkspaceIssueTypes(workspaceSlug);
  const typeId = getIssueById(issueId)?.type_id;
  return typeId ? typeMap[typeId] : undefined;
};

/** Whether a work item is an acceptance (kind approval): it has an acceptance panel. */
export const useIsApprovalWorkItem = (workspaceSlug: string | undefined, issueId: string): boolean =>
  getIssueTypeKind(useWorkItemType(workspaceSlug, issueId)) === "approval";

/**
 * Whether the engine owns the state of a work item (kind approval or review): the manual state control is hidden and
 * the server refuses the change (`WORK_ITEM_STATE_SYSTEM_MANAGED`).
 */
export const useIsSystemManagedWorkItem = (workspaceSlug: string | undefined, issueId: string): boolean =>
  isSystemManagedType(useWorkItemType(workspaceSlug, issueId));

/**
 * The acceptance of a work item, fetched once per key and kept in the approval store. It is read again when the person
 * returns to the window; `refresh` reads it now. Nothing is fetched while `enabled` is false.
 */
export const useAcceptance = (
  workspaceSlug: string | undefined,
  projectId: string | undefined,
  issueId: string,
  enabled: boolean,
  options: { revalidateOnFocus?: boolean } = {}
): { approval: TApproval | undefined; isLoading: boolean; error: unknown; refresh: () => Promise<unknown> } => {
  const store = useApproval();
  const key = enabled && workspaceSlug && projectId ? `ACCEPTANCE_${workspaceSlug}_${projectId}_${issueId}` : null;
  const { isLoading, error, mutate } = useSWR(key, () => store.fetchApproval(workspaceSlug!, projectId!, issueId), {
    revalidateOnFocus: options.revalidateOnFocus ?? true,
    shouldRetryOnError: false,
  });
  return { approval: store.getApproval(issueId), isLoading, error, refresh: () => mutate() };
};
