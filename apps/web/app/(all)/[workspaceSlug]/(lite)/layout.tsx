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
import { DuplicateCancelConfirmModal } from "@/components/workflow/duplicate-cancel-confirm-modal";
import { ParentReopenConfirmModal } from "@/components/workflow/parent-reopen-confirm-modal";
import { RescheduleConfirmModal } from "@/components/workflow/reschedule-confirm-modal";

/** The "My tasks" (Lite) app: a small surface over the person's own work items (`docs/lite.md`) */
export default function LiteLayout() {
  return (
    <AppRailAppGuard appKey="lite">
      <ProjectsAppPowerKProvider />
      {/* the questions the store asks when a change of state or dates has side effects, as in the Projects app */}
      <ParentReopenConfirmModal />
      <DuplicateCancelConfirmModal />
      <RescheduleConfirmModal />
      <div className="relative flex h-full w-full flex-col overflow-hidden rounded-lg border border-subtle">
        <div className="relative flex size-full overflow-hidden">
          <AppRailAppSidebar appKey="lite" />
          <main className="relative flex h-full w-full min-w-0 flex-col overflow-hidden bg-surface-1">
            <Outlet />
          </main>
        </div>
        <StickyActionBarHost />
      </div>
    </AppRailAppGuard>
  );
}
