/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useEffect, useMemo } from "react";
import { observer } from "mobx-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Button } from "@makeplane/propel/components/button";
import { ArchiveOutline } from "@makeplane/propel/icons";
import { MAX_WIKI_DEPTH } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import { flattenWikiTree, getWikiAncestorIds } from "@plane/utils";
import { SidebarNavItem } from "@/components/sidebar/sidebar-navigation";
import { useCreateWikiPage, useWikiExpanded, useWikiPages, useWikiSlug } from "./hooks";
import { ProjectPagesSection } from "./project-pages-section";
import { WikiTreeRowItem } from "./tree-row";

/** The open page's id, read from `/:slug/wiki/:pageId` */
const useOpenPageId = (slug: string): string | undefined => {
  const pathname = usePathname();
  const match = pathname.match(new RegExp(`^/${slug}/wiki/([^/]+)/?$`));
  return match?.[1] && match[1] !== "archived" ? match[1] : undefined;
};

/** The workspace pages as a tree with the page that is open unfolded, then the project pages */
export const WikiSidebarTree = observer(function WikiSidebarTree() {
  const { t } = useTranslation();
  const slug = useWikiSlug();
  const { tree, data, isListLoaded } = useWikiPages();
  const { expanded, toggle, expandAll } = useWikiExpanded(slug);
  const createPage = useCreateWikiPage();
  const openPageId = useOpenPageId(slug);
  const pathname = usePathname();

  const pages = Object.values(data).filter((page): page is typeof page & { id: string } => !!page.id);
  const openAncestors = useMemo(
    () => (openPageId ? getWikiAncestorIds(pages, openPageId) : []),
    // eslint-disable-next-line react-hooks/exhaustive-deps -- the tree changes with the pages' parents
    [openPageId, pages.map((page) => `${page.id}:${page.parent}`).join()]
  );
  useEffect(() => {
    if (openAncestors.length > 0) expandAll(openAncestors);
  }, [openAncestors, expandAll]);

  const rows = flattenWikiTree(tree, expanded);
  const depthOf = (id: string) => getWikiAncestorIds(pages, id).length + 1;

  return (
    <div className="flex flex-col gap-0.5">
      <Button
        variant="secondary"
        size="md"
        stretch="full"
        label={t("wiki_app.new_page")}
        onClick={() => createPage()}
      />
      <span className="px-2 pt-3 text-11 font-medium text-tertiary uppercase">{t("wiki_app.workspace_pages")}</span>
      {isListLoaded && rows.length === 0 && <p className="px-2 text-12 text-tertiary">{t("wiki_app.empty_title")}</p>}
      {rows.map((row) => (
        <WikiTreeRowItem
          key={row.page.id}
          row={row}
          href={`/${slug}/wiki/${row.page.id}`}
          isActive={row.page.id === openPageId}
          onToggle={toggle}
          onAddSubpage={depthOf(row.page.id) < MAX_WIKI_DEPTH ? (id) => createPage(id) : undefined}
        />
      ))}
      <Link href={`/${slug}/wiki/archived`} className="pt-2">
        <SidebarNavItem isActive={pathname.replace(/\/$/, "") === `/${slug}/wiki/archived`}>
          <div className="flex items-center gap-1.5 py-[1px]">
            <ArchiveOutline className="size-4 shrink-0" />
            <span className="text-13">{t("wiki_app.archived")}</span>
          </div>
        </SidebarNavItem>
      </Link>
      <ProjectPagesSection />
    </div>
  );
});
