/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { Fragment, useState } from "react";
import { observer } from "mobx-react";
import Link from "next/link";
import { Button } from "@makeplane/propel/components/button";
import { MAX_WIKI_DEPTH } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import { getPageName, getWikiAncestorIds } from "@plane/utils";
import type { TWorkspacePage } from "@/store/pages/workspace-page";
import { useCreateWikiPage, useWikiPages, useWikiSlug } from "./hooks";
import { PageHeaderActions } from "@/components/pages/header/actions";
import { PageSyncingBadge } from "@/components/pages/header/syncing-badge";
import { EPageStoreType } from "@/hooks/store";
import { MovePageModal } from "./move-page-modal";

/**
 * Above an open workspace page: the path to it, "New subpage" and "Move" (nesting), and the same page actions as a
 * project page has (lock, archive and restore, delete, access, version history, export), which reach the other
 * editors of the page through the collaboration channel
 */
export const WikiPageBar = observer(function WikiPageBar({ page }: { page: TWorkspacePage }) {
  const { t } = useTranslation();
  const slug = useWikiSlug();
  const { data, getPageById } = useWikiPages();
  const createPage = useCreateWikiPage();
  const [isMoving, setIsMoving] = useState(false);

  const pages = Object.values(data).filter(
    (candidate): candidate is typeof candidate & { id: string } => !!candidate.id
  );
  const ancestors = page.id ? getWikiAncestorIds(pages, page.id).toReversed() : [];
  const canAdd = !page.archived_at && ancestors.length + 2 <= MAX_WIKI_DEPTH && page.canCurrentUserEditPage;

  return (
    <div className="flex items-center justify-between gap-2 border-b border-subtle px-4 py-1.5">
      <nav className="flex min-w-0 items-center gap-1 text-13 text-tertiary" aria-label={t("wiki_app.workspace_pages")}>
        <Link href={`/${slug}/wiki`} className="shrink-0 hover:text-primary">
          {t("wiki_app.title")}
        </Link>
        {ancestors.map((id) => (
          <Fragment key={id}>
            <span aria-hidden>/</span>
            <Link href={`/${slug}/wiki/${id}`} className="truncate hover:text-primary">
              {getPageName(getPageById(id)?.name)}
            </Link>
          </Fragment>
        ))}
      </nav>
      <div className="flex shrink-0 items-center gap-1">
        <PageSyncingBadge syncStatus={page.isSyncingWithServer} />
        <PageHeaderActions page={page} storeType={EPageStoreType.WORKSPACE} />
        {canAdd && page.id && (
          <Button
            variant="secondary"
            size="sm"
            stretch="auto"
            label={t("wiki_app.new_subpage")}
            onClick={() => createPage(page.id ?? null)}
          />
        )}
        {page.canCurrentUserMovePage && (
          <Button
            variant="secondary"
            size="sm"
            stretch="auto"
            label={t("wiki_app.move")}
            onClick={() => setIsMoving(true)}
          />
        )}
      </div>
      {isMoving && <MovePageModal page={page} isOpen onClose={() => setIsMoving(false)} />}
    </div>
  );
});
