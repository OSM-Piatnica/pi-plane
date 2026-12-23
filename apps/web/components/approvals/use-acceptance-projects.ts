/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import useSWR from "swr";
import { useProject } from "@/hooks/store/use-project";
import { useUser } from "@/hooks/store/user/user-user";

/**
 * The projects a new acceptance can be started in. An acceptance is a work item of the approval type, so only projects
 * that use work item types can have one. The workspace layout loads a short list of projects without that setting, so
 * the full list is fetched here; until it arrives the answer is not known (`isLoading`).
 */
export const useAcceptanceProjects = (workspaceSlug: string) => {
  const { fetchProjects, fetchStatus, getProjectById } = useProject();
  const { projectsWithCreatePermissions } = useUser();

  const { error } = useSWR(
    workspaceSlug ? `WORKSPACE_PROJECTS_${workspaceSlug}` : null,
    workspaceSlug ? () => fetchProjects(workspaceSlug) : null,
    { revalidateIfStale: false, revalidateOnFocus: false }
  );

  const projectIds = Object.keys(projectsWithCreatePermissions ?? {}).filter(
    (projectId) => getProjectById(projectId)?.is_issue_type_enabled
  );

  return { projectIds, isLoading: fetchStatus !== "complete" && !error };
};
