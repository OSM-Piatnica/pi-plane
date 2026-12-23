/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import Link from "next/link";
import { useParams, usePathname, useSearchParams } from "next/navigation";
import { useTranslation } from "@plane/i18n";
import { APPROVAL_LIST_SECTIONS } from "@plane/utils";
import { SidebarNavItem } from "@/components/sidebar/sidebar-navigation";
import { getApprovalsPath, parseApprovalSection } from "@/helpers/approvals";
import { useAppTheme } from "@/hooks/store/use-app-theme";
import { useSectionCounts } from "./use-section-counts";

/** The sections of the Approvals app in its sidebar: waiting for my approval, owned by me, all */
export const ApprovalsSidebarNavigation = observer(function ApprovalsSidebarNavigation() {
  const { t } = useTranslation();
  const { workspaceSlug } = useParams();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const { toggleSidebar } = useAppTheme();
  const slug = workspaceSlug?.toString() ?? "";
  const isList = pathname.replace(/\/$/, "") === `/${slug}/approvals`;
  const current = parseApprovalSection(searchParams.get("section"));
  const sectionCounts = useSectionCounts(slug, pathname, isList);

  return (
    <nav className="flex flex-col gap-0.5" aria-label={t("app_rail.apps.approvals")}>
      {APPROVAL_LIST_SECTIONS.map((section) => (
        <Link
          key={section}
          href={getApprovalsPath(slug, section)}
          onClick={() => {
            if (window.innerWidth < 768) toggleSidebar();
          }}
        >
          <SidebarNavItem isActive={isList && current === section}>
            <div className="flex w-full items-center justify-between gap-1.5 py-[1px]">
              <span className="truncate text-13 font-medium">{t(`approvals_app.sections.${section}`)}</span>
              <span className="text-12 text-tertiary">{sectionCounts[section]}</span>
            </div>
          </SidebarNavItem>
        </Link>
      ))}
    </nav>
  );
});
