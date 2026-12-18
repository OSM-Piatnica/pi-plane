/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { useParams } from "next/navigation";
import { Outlet } from "react-router";
import useSWR from "swr";
import { AppRailAppGuard } from "@/components/app-rail/app-guard";
import { AppRailAppSidebar } from "@/components/app-rail/app-sidebar";
import { useWikiPages } from "@/components/wiki/hooks";
import { StickyActionBarHost } from "@/components/stickies/action-bar-host";
import { ProjectsAppPowerKProvider } from "@/components/power-k/projects-app-provider";

/** Loads the workspace pages and the project pages once, for the sidebar and the pages of the app */
const WikiLoader = observer(function WikiLoader() {
  const { workspaceSlug } = useParams();
  const { fetchPagesList, fetchProjectPages } = useWikiPages();
  const slug = workspaceSlug?.toString();
  useSWR(slug ? `WIKI_PAGES_${slug}` : null, slug ? () => fetchPagesList(slug) : null, { revalidateOnFocus: true });
  useSWR(slug ? `WIKI_PROJECT_PAGES_${slug}` : null, slug ? () => fetchProjectPages(slug) : null, {
    revalidateOnFocus: false,
  });
  return null;
});

/** The Wiki app: workspace pages with nesting, and the project pages the person may open (`docs/wiki.md`) */
export default function WikiLayout() {
  return (
    <AppRailAppGuard appKey="wiki">
      <ProjectsAppPowerKProvider />
      <WikiLoader />
      <div className="relative flex h-full w-full flex-col overflow-hidden rounded-lg border border-subtle">
        <div className="relative flex size-full overflow-hidden">
          <AppRailAppSidebar appKey="wiki" />
          <main className="relative flex h-full w-full flex-col overflow-hidden bg-surface-1">
            <Outlet />
          </main>
        </div>
        <StickyActionBarHost />
      </div>
    </AppRailAppGuard>
  );
}
