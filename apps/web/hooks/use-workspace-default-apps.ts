/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useCallback } from "react";
import useSWR from "swr";
import type { TWorkspaceDefaultAppRole, TWorkspaceDefaultApps } from "@plane/types";
import { WorkspaceService } from "@/services/workspace.service";

const workspaceService = new WorkspaceService();

export const getWorkspaceDefaultAppsKey = (workspaceSlug: string) => `WORKSPACE_DEFAULT_APPS_${workspaceSlug}`;

type TUseWorkspaceDefaultApps = {
  data: TWorkspaceDefaultApps | undefined;
  /** The workspace default for the caller's role, an app key or undefined (none, not loaded or failed) */
  roleDefaultAppKey: string | undefined;
  /** True once the request has ended, successfully or not: the landing must not wait for a failed one */
  isSettled: boolean;
  /** Admins only: sets or clears the default app of one role, and refreshes what is shown */
  setRoleDefault: (role: TWorkspaceDefaultAppRole, app: string | null) => Promise<void>;
};

/**
 * The workspace's default app per role (see `docs/app-rail.md`, "Default app per role"). Shared by the
 * landing, the customise navigation dialog and the Features settings page: they use one SWR key.
 */
export const useWorkspaceDefaultApps = (workspaceSlug: string | undefined): TUseWorkspaceDefaultApps => {
  const { data, error, mutate } = useSWR<TWorkspaceDefaultApps>(
    workspaceSlug ? getWorkspaceDefaultAppsKey(workspaceSlug) : null,
    workspaceSlug ? () => workspaceService.getWorkspaceDefaultApps(workspaceSlug) : null,
    { revalidateOnFocus: false, shouldRetryOnError: false }
  );

  const setRoleDefault = useCallback(
    async (role: TWorkspaceDefaultAppRole, app: string | null) => {
      if (!workspaceSlug) return;
      const next = await workspaceService.updateWorkspaceDefaultApps(workspaceSlug, { [role]: app });
      await mutate(next, { revalidate: false });
    },
    [workspaceSlug, mutate]
  );

  return {
    data,
    roleDefaultAppKey: data?.default_app ?? undefined,
    isSettled: data !== undefined || error !== undefined,
    setRoleDefault,
  };
};
