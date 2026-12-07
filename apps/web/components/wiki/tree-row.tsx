/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import Link from "next/link";
import { observer } from "mobx-react";
import { ChevronDownOutline, ChevronRightOutline, PagesOutline, AddOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import type { TWikiTreeRow } from "@plane/types";
import { cn, getPageName } from "@plane/utils";
import { SidebarNavItem } from "@/components/sidebar/sidebar-navigation";

type Props = {
  row: TWikiTreeRow;
  href: string;
  isActive: boolean;
  onToggle: (id: string) => void;
  /** adds a subpage; missing where the nesting limit is reached */
  onAddSubpage?: (id: string) => void;
};

/**
 * One page of a wiki tree in a sidebar: fold button, link and (workspace pages) the "add subpage" button. An
 * observer, so the name follows the title being typed (the tree only reads names while it sorts equal orders).
 */
export const WikiTreeRowItem = observer(function WikiTreeRowItem({
  row,
  href,
  isActive,
  onToggle,
  onAddSubpage,
}: Props) {
  const { t } = useTranslation();
  const { page, depth, hasChildren, isExpanded } = row;
  const name = getPageName(page.name);
  return (
    <div className="group/wiki-row flex items-center" style={{ paddingLeft: (depth - 1) * 12 }}>
      <button
        type="button"
        className={cn(
          "grid size-5 shrink-0 place-items-center rounded-sm text-tertiary hover:bg-layer-transparent-hover",
          !hasChildren && "invisible"
        )}
        aria-label={t(isExpanded ? "wiki_app.collapse" : "wiki_app.expand", { name })}
        aria-expanded={isExpanded}
        tabIndex={hasChildren ? 0 : -1}
        onClick={() => onToggle(page.id)}
      >
        {isExpanded ? <ChevronDownOutline className="size-3" /> : <ChevronRightOutline className="size-3" />}
      </button>
      <Link href={href} className="min-w-0 flex-1">
        <SidebarNavItem isActive={isActive}>
          <div className="flex min-w-0 items-center gap-1.5 py-[1px]">
            <PagesOutline className="size-4 shrink-0" />
            <span className="truncate text-13">{name}</span>
          </div>
        </SidebarNavItem>
      </Link>
      {onAddSubpage && (
        <button
          type="button"
          className="grid size-5 shrink-0 place-items-center rounded-sm text-tertiary opacity-0 group-hover/wiki-row:opacity-100 hover:bg-layer-transparent-hover focus-visible:opacity-100"
          aria-label={t("wiki_app.new_subpage")}
          onClick={() => onAddSubpage(page.id)}
        >
          <AddOutline className="size-3" />
        </button>
      )}
    </div>
  );
});
