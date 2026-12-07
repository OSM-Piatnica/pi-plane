/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * Modified by Okręgowa Spółdzielnia Mleczarska w Piątnicy in 2026.
 * See the LICENSE file for details.
 */

import type { ReactNode } from "react";
import { observer } from "mobx-react";
import { usePathname } from "next/navigation";
import { useParams } from "react-router";
// components
import { isLiteAppPath, shouldShowSidebarToggle } from "@/helpers/lite-mobile";
import { AppSidebarToggleButton } from "@/components/sidebar/sidebar-toggle-button";
// hooks
import { useAppTheme } from "@/hooks/store/use-app-theme";
import { useProjectNavigationPreferences } from "@/hooks/use-navigation-preferences";

export const ExtendedAppHeader = observer(function ExtendedAppHeader(props: { header: ReactNode }) {
  const { header } = props;
  // params
  const { workspaceSlug, projectId, workItem } = useParams();
  const pathname = usePathname();
  // preferences
  const { preferences: projectPreferences } = useProjectNavigationPreferences();
  // store hooks
  const { sidebarCollapsed } = useAppTheme();
  // derived values
  // Lite has no navigation of its own below its sidebar: its work item page needs the button too (docs/lite.md)
  const shouldShowSidebarToggleButton = shouldShowSidebarToggle({
    isAccordionNavigation: projectPreferences.navigationMode === "ACCORDION",
    projectId,
    workItem,
    isLiteApp: isLiteAppPath(pathname, workspaceSlug),
  });

  return (
    <>
      {sidebarCollapsed && shouldShowSidebarToggleButton && <AppSidebarToggleButton />}
      <div className="w-full">{header}</div>
    </>
  );
});
