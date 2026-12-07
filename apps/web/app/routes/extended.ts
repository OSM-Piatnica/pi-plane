/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * Modified by Okręgowa Spółdzielnia Mleczarska w Piątnicy in 2026.
 * See the LICENSE file for details.
 */

import { layout, route } from "@react-router/dev/routes";
import type { RouteConfigEntry } from "@react-router/dev/routes";

export const extendedRoutes: RouteConfigEntry[] = [
  layout("./(all)/layout.tsx", [
    layout("./(all)/[workspaceSlug]/layout.tsx", [
      layout("./(all)/[workspaceSlug]/(projects)/layout.tsx", [
        layout("./(all)/[workspaceSlug]/(projects)/browse/[workItem]/layout.tsx", [
          // Compact work item link of the instance's default workspace (see `app/compat/next/route-policy-context`)
          route("i/:workItem", "./(all)/short-work-item/page.tsx"),
        ]),
      ]),
      // The Initiatives rail app (`docs/initiatives.md`, `docs/app-rail.md`)
      layout("./(all)/[workspaceSlug]/(initiatives)/layout.tsx", [
        route(":workspaceSlug/initiatives", "./(all)/[workspaceSlug]/(initiatives)/initiatives/page.tsx"),
        // the roadmap timeline (roadmap F4); a fixed segment ranks above `:initiativeId`
        route(
          ":workspaceSlug/initiatives/roadmap",
          "./(all)/[workspaceSlug]/(initiatives)/initiatives/roadmap/page.tsx"
        ),
        route(
          ":workspaceSlug/initiatives/:initiativeId",
          "./(all)/[workspaceSlug]/(initiatives)/initiatives/[initiativeId]/page.tsx"
        ),
      ]),
      // The Approvals rail app (`docs/approvals-app.md`, `docs/app-rail.md`)
      layout("./(all)/[workspaceSlug]/(approvals)/layout.tsx", [
        route(":workspaceSlug/approvals", "./(all)/[workspaceSlug]/(approvals)/approvals/page.tsx"),
        route(
          ":workspaceSlug/approvals/:projectId/:issueId",
          "./(all)/[workspaceSlug]/(approvals)/approvals/[projectId]/[issueId]/page.tsx"
        ),
      ]),
      // The Wiki rail app (`docs/wiki.md`, `docs/app-rail.md`); the fixed segment "archived" ranks above `:pageId`
      layout("./(all)/[workspaceSlug]/(wiki)/layout.tsx", [
        route(":workspaceSlug/wiki", "./(all)/[workspaceSlug]/(wiki)/wiki/page.tsx"),
        route(":workspaceSlug/wiki/archived", "./(all)/[workspaceSlug]/(wiki)/wiki/archived/page.tsx"),
        route(":workspaceSlug/wiki/:pageId", "./(all)/[workspaceSlug]/(wiki)/wiki/[pageId]/page.tsx"),
      ]),
      // The "My tasks" (Lite) rail app (`docs/lite.md`, `docs/app-rail.md`)
      layout("./(all)/[workspaceSlug]/(lite)/layout.tsx", [
        route(":workspaceSlug/my-tasks", "./(all)/[workspaceSlug]/(lite)/my-tasks/page.tsx"),
        route(":workspaceSlug/my-tasks/board", "./(all)/[workspaceSlug]/(lite)/my-tasks/board/page.tsx"),
        // a work item by its key, `/my-tasks/ABC-12`; "board" is not a key, so it never reaches this route
        route(":workspaceSlug/my-tasks/:workItem", "./(all)/[workspaceSlug]/(lite)/my-tasks/[workItem]/page.tsx"),
      ]),
    ]),
  ]),
];
