/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { useParams } from "next/navigation";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { getPageName } from "@plane/utils";
import { AppEmptyState } from "@/components/app-rail/app-empty-state";
import { ContentWrapper } from "@/components/core/content-wrapper";
import { PageHead } from "@/components/core/page-title";
import { useWikiPages } from "@/components/wiki/hooks";

/** The archived workspace pages: restore them, or delete them for good (owner or workspace admin) */
function WikiArchivedPage() {
  const { t } = useTranslation();
  const slug = useParams().workspaceSlug?.toString() ?? "";
  const { archivedPageIds, getPageById, fetchArchivedPages, fetchPagesList, removePage } = useWikiPages();
  const { mutate } = useSWR(`WIKI_ARCHIVED_${slug}`, () => fetchArchivedPages(slug));

  const act = async (run: () => Promise<void>) => {
    try {
      await run();
      await Promise.all([mutate(), fetchPagesList(slug)]);
    } catch {
      setToast({ type: "error", title: t("toast.error"), message: t("toast.error") });
    }
  };

  return (
    <>
      <PageHead title={t("wiki_app.archived")} />
      <ContentWrapper>
        <div className="mx-auto flex w-full max-w-2xl flex-col gap-2 p-6">
          <h1 className="text-16 font-semibold text-primary">{t("wiki_app.archived")}</h1>
          {archivedPageIds.length === 0 && (
            <AppEmptyState title={t("wiki_app.archived")} description={t("wiki_app.archived_empty")} />
          )}
          {archivedPageIds.map((id) => {
            const page = getPageById(id);
            if (!page) return null;
            return (
              <div
                key={id}
                className="flex items-center justify-between gap-2 rounded-md border border-subtle px-3 py-2"
              >
                <span className="truncate text-13 text-primary">{getPageName(page.name)}</span>
                <div className="flex shrink-0 gap-1">
                  {page.canCurrentUserArchivePage && (
                    <Button
                      variant="secondary"
                      size="sm"
                      stretch="auto"
                      label={t("restore")}
                      onClick={() => act(() => page.restore({}))}
                    />
                  )}
                  {page.canCurrentUserDeletePage && (
                    <Button
                      variant="danger-outline"
                      size="sm"
                      stretch="auto"
                      label={t("delete")}
                      onClick={() => act(() => removePage({ pageId: id }))}
                    />
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </ContentWrapper>
    </>
  );
}

export default observer(WikiArchivedPage);
