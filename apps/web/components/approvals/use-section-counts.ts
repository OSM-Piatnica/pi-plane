/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import useSWR from "swr";
import { useApproval } from "@/hooks/store/use-approval";
import { useApprovalList } from "@/hooks/store/use-approval-list";

/**
 * The numbers next to the sections in the sidebar. The list page brings them with the list; any other page of the app
 * asks for them when it is opened and again after an acceptance is read anew (a decision, a new version, an edit).
 */
export const useSectionCounts = (workspaceSlug: string, pathname: string, isList: boolean) => {
  const { sectionCounts, fetchSectionCounts } = useApprovalList();
  const { revision } = useApproval();

  useSWR(
    workspaceSlug && !isList ? `APPROVAL_SECTION_COUNTS_${workspaceSlug}_${pathname}_${revision}` : null,
    () => fetchSectionCounts(workspaceSlug),
    { revalidateOnFocus: true }
  );

  return sectionCounts;
};
