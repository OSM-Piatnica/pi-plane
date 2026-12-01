/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { ComponentType } from "react";
import { observer } from "mobx-react";
import Link from "next/link";
import { useParams, usePathname } from "next/navigation";
import { BoardLayoutOutline, HomeOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { SidebarNavItem } from "@/components/sidebar/sidebar-navigation";
import { useAppTheme } from "@/hooks/store/use-app-theme";

type TLitePage = {
  key: string;
  i18n_label: string;
  /** Path below `/:workspaceSlug/my-tasks/`, "" for the home */
  path: string;
  icon: ComponentType<{ className?: string }>;
};

/** The pages of the Lite app, in sidebar order */
const LITE_PAGES: TLitePage[] = [
  { key: "home", i18n_label: "lite.home.title", path: "", icon: HomeOutline },
  { key: "board", i18n_label: "lite.board.title", path: "board", icon: BoardLayoutOutline },
];

/** The pages of the "My tasks" app in its sidebar */
export const LiteSidebarNavigation = observer(function LiteSidebarNavigation() {
  const { t } = useTranslation();
  const { workspaceSlug } = useParams();
  const pathname = usePathname();
  const { toggleSidebar } = useAppTheme();
  const base = `/${workspaceSlug?.toString() ?? ""}/my-tasks`;
  const current = pathname.replace(/\/$/, "");

  return (
    <nav className="flex flex-col gap-0.5">
      {LITE_PAGES.map((page) => {
        const href = page.path ? `${base}/${page.path}` : base;
        const PageIcon = page.icon;
        return (
          <Link
            key={page.key}
            href={`${href}/`}
            onClick={() => {
              if (window.innerWidth < 768) toggleSidebar();
            }}
          >
            <SidebarNavItem isActive={current === href}>
              <div className="flex items-center gap-1.5 py-[1px]">
                <PageIcon className="size-4 shrink-0" />
                <span className="text-13 font-medium">{t(page.i18n_label)}</span>
              </div>
            </SidebarNavItem>
          </Link>
        );
      })}
    </nav>
  );
});
