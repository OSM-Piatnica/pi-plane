/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { Outlet } from "react-router";
import { AppRailAppGuard } from "@/components/app-rail/app-guard";
import { AppRailAppSidebar } from "@/components/app-rail/app-sidebar";
import { StickyActionBarHost } from "@/components/stickies/action-bar-host";
import { ProjectsAppPowerKProvider } from "@/components/power-k/projects-app-provider";

/** The Approvals app: the acceptances the person approves or owns (`docs/approvals-app.md`) */
export default function ApprovalsLayout() {
  return (
    <AppRailAppGuard appKey="approvals">
      <ProjectsAppPowerKProvider />
      <div className="relative flex h-full w-full flex-col overflow-hidden rounded-lg border border-subtle">
        <div className="relative flex size-full overflow-hidden">
          <AppRailAppSidebar appKey="approvals" />
          <main className="relative flex h-full w-full flex-col overflow-hidden bg-surface-1">
            <Outlet />
          </main>
        </div>
        <StickyActionBarHost />
      </div>
    </AppRailAppGuard>
  );
}
