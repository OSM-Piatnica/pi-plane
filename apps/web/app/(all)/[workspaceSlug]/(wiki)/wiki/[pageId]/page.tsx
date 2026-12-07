/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import Link from "next/link";
import useSWR from "swr";
import { Button } from "@makeplane/propel/elements/button";
import { useTranslation } from "@plane/i18n";
import { LogoSpinner } from "@/components/common/logo-spinner";
import { PageHead } from "@/components/core/page-title";
import { PageRoot } from "@/components/pages/editor/page-root";
import { WikiPageBar } from "@/components/wiki/page-bar";
import { useWikiPages } from "@/components/wiki/hooks";
import { useWikiPageRootProps } from "@/components/wiki/use-page-root-props";
import { EPageStoreType } from "@/hooks/store";
import type { TWorkspacePage } from "@/store/pages/workspace-page";
import type { Route } from "./+types/page";

function NotFound({ workspaceSlug }: { workspaceSlug: string }) {
  const { t } = useTranslation();
  return (
    <div className="flex h-full w-full flex-col items-center justify-center">
      <h3 className="text-center text-16 font-semibold">{t("page_ui.not_found.title")}</h3>
      <p className="mt-3 text-center text-13 text-secondary">{t("page_ui.not_found.description")}</p>
      <Button
        variant="secondary"
        size="sm"
        stretch="auto"
        render={<Link href={`/${workspaceSlug}/wiki`} className="mt-5" />}
      >
        {t("page_ui.not_found.view_other_pages")}
      </Button>
    </div>
  );
}

/** The editor of one workspace page, with the same collaboration as a project page */
const OpenPage = observer(function OpenPage({ workspaceSlug, page }: { workspaceSlug: string; page: TWorkspacePage }) {
  const { handlers, config, webhookConnectionParams } = useWikiPageRootProps(workspaceSlug, page);
  return (
    <>
      <PageHead title={page.name} />
      <div className="flex h-full flex-col">
        <WikiPageBar page={page} />
        <div className="relative flex h-full w-full flex-shrink-0 flex-col overflow-hidden">
          <PageRoot
            config={config}
            handlers={handlers}
            storeType={EPageStoreType.WORKSPACE}
            page={page}
            webhookConnectionParams={webhookConnectionParams}
            workspaceSlug={workspaceSlug}
          />
        </div>
      </div>
    </>
  );
});

function WikiPageDetailsPage({ params }: Route.ComponentProps) {
  const { workspaceSlug, pageId } = params;
  const { fetchPageDetails, getPageById } = useWikiPages();
  const { error } = useSWR(`WIKI_PAGE_${pageId}`, () => fetchPageDetails(workspaceSlug, pageId), {
    revalidateIfStale: true,
    revalidateOnFocus: true,
  });
  const page = getPageById(pageId);

  if (!page && !error)
    return (
      <div className="grid size-full place-items-center">
        <LogoSpinner />
      </div>
    );
  if (error || !page || !page.canCurrentUserAccessPage) return <NotFound workspaceSlug={workspaceSlug} />;
  return <OpenPage key={page.id} workspaceSlug={workspaceSlug} page={page} />;
}

export default observer(WikiPageDetailsPage);
