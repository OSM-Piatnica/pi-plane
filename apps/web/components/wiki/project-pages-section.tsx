/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useMemo, useState } from "react";
import { observer } from "mobx-react";
import Link from "next/link";
import { ChevronDownOutline, ChevronRightOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import type { TWikiProjectPages } from "@plane/types";
import { buildWikiTree, flattenWikiTree } from "@plane/utils";
import { WikiTreeRowItem } from "./tree-row";
import { useWikiPages, useWikiSlug } from "./hooks";

const noop = () => undefined;

function ProjectGroup({ group, slug }: { group: TWikiProjectPages; slug: string }) {
  const { t } = useTranslation();
  const [isOpen, setIsOpen] = useState(false);
  const rows = useMemo(() => {
    const pages = group.pages.map((page) => ({ ...page, sort_order: undefined }));
    return flattenWikiTree(buildWikiTree(pages), new Set(pages.map((page) => page.id)));
  }, [group.pages]);
  const projectHref = `/${slug}/projects/${group.project.id}/pages`;
  return (
    <div className="flex flex-col gap-0.5">
      <button
        type="button"
        className="flex items-center gap-1 rounded-sm px-1 py-0.5 text-left text-13 font-medium text-secondary hover:bg-layer-transparent-hover"
        aria-expanded={isOpen}
        onClick={() => setIsOpen((open) => !open)}
      >
        {isOpen ? <ChevronDownOutline className="size-3" /> : <ChevronRightOutline className="size-3" />}
        <span className="truncate">{group.project.name}</span>
      </button>
      {isOpen && (
        <>
          {rows.map((row) => (
            <WikiTreeRowItem
              key={row.page.id}
              row={row}
              href={`/${slug}/projects/${group.project.id}/pages/${row.page.id}`}
              isActive={false}
              onToggle={noop}
            />
          ))}
          {group.has_more && (
            <Link href={projectHref} className="px-2 pt-1 text-12 text-accent-primary hover:underline">
              {t("wiki_app.more_pages")}
            </Link>
          )}
        </>
      )}
    </div>
  );
}

/** The project pages the person may open, grouped by project (each group folded until opened) */
export const ProjectPagesSection = observer(function ProjectPagesSection() {
  const { t } = useTranslation();
  const slug = useWikiSlug();
  const { projectPages, isProjectPagesLoaded } = useWikiPages();
  return (
    <div className="flex flex-col gap-1 pt-3">
      <span className="px-2 text-11 font-medium text-tertiary uppercase">{t("wiki_app.project_pages")}</span>
      {isProjectPagesLoaded && projectPages.length === 0 && (
        <p className="px-2 text-12 text-tertiary">{t("wiki_app.projects_empty")}</p>
      )}
      {projectPages.map((group) => (
        <ProjectGroup key={group.project.id} group={group} slug={slug} />
      ))}
    </div>
  );
});
