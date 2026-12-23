/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { EUserPermissions, EUserPermissionsLevel } from "@plane/constants";
import { useUserPermissions } from "@/hooks/store/user";

/**
 * Whether the person's project role lets them upload a file. The project is passed in, because a work item page
 * (`/browse/KEY-1/`) has no project in its address for the permission check to fall back on.
 */
export const useCanUploadVersion = (workspaceSlug: string, projectId: string): boolean => {
  const { allowPermissions } = useUserPermissions();
  return allowPermissions(
    [EUserPermissions.ADMIN, EUserPermissions.MEMBER],
    EUserPermissionsLevel.PROJECT,
    workspaceSlug,
    projectId
  );
};
