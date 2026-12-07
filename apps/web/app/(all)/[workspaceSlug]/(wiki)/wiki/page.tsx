/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { Button } from "@makeplane/propel/components/button";
import { BookClosedOutline } from "@makeplane/propel/icons";
import { Breadcrumbs } from "@plane/blocks/breadcrumb";
import { Header } from "@plane/blocks/layout";
import { useTranslation } from "@plane/i18n";
import { AppEmptyState } from "@/components/app-rail/app-empty-state";
import { BreadcrumbLink } from "@/components/common/breadcrumb-link";
import { AppHeader } from "@/components/core/app-header";
import { ContentWrapper } from "@/components/core/content-wrapper";
import { PageHead } from "@/components/core/page-title";
import { useCreateWikiPage, useWikiPages } from "@/components/wiki/hooks";

/** The home of the Wiki app: where to start, and the first page when there is none */
function WikiHomePage() {
  const { t } = useTranslation();
  const { isListLoaded, tree } = useWikiPages();
  const createPage = useCreateWikiPage();
  const isEmpty = isListLoaded && tree.length === 0;

  const header = (
    <Header>
      <Header.LeftItem>
        <Breadcrumbs>
          <Breadcrumbs.Item
            component={
              <BreadcrumbLink
                label={t("wiki_app.title")}
                icon={<BookClosedOutline className="size-4 text-tertiary" />}
              />
            }
          />
        </Breadcrumbs>
      </Header.LeftItem>
      <Header.RightItem>
        <Button
          variant="primary"
          size="md"
          stretch="auto"
          label={t("wiki_app.new_page")}
          onClick={() => createPage()}
        />
      </Header.RightItem>
    </Header>
  );

  return (
    <>
      <PageHead title={t("wiki_app.title")} />
      <AppHeader header={header} />
      <ContentWrapper>
        <div className="grid size-full place-items-center p-6">
          <AppEmptyState
            title={isEmpty ? t("wiki_app.empty_title") : t("wiki_app.title")}
            description={isEmpty ? t("wiki_app.empty_description") : t("wiki_app.home_description")}
            withProjectsLink
          />
        </div>
      </ContentWrapper>
    </>
  );
}

export default observer(WikiHomePage);
