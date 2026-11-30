/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useCallback } from "react";
import { observer } from "mobx-react";
import { useParams } from "next/navigation";
import useSWR from "swr";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { CheckSquareOutline, RefreshOutline } from "@makeplane/propel/icons";
import { Breadcrumbs } from "@plane/blocks/breadcrumb";
import { Header } from "@plane/blocks/layout";
import { useTranslation } from "@plane/i18n";
import { BreadcrumbLink } from "@/components/common/breadcrumb-link";
import { AppHeader } from "@/components/core/app-header";
import { ContentWrapper } from "@/components/core/content-wrapper";
import { PageHead } from "@/components/core/page-title";
import { LiteHome } from "@/components/lite/home";
import { LitePeekOverview } from "@/components/lite/peek-overview";
import { useLite } from "@/hooks/store/use-lite";

/** The Lite home, "Today and next" (`docs/lite.md`) */
function LiteHomePage() {
  const { t } = useTranslation();
  const { workspaceSlug } = useParams();
  const slug = workspaceSlug?.toString() ?? "";
  const { fetchFocus } = useLite();
  const { error, mutate, isValidating } = useSWR(slug ? `LITE_FOCUS_${slug}` : null, () => fetchFocus(slug), {
    revalidateOnFocus: true,
  });
  const refresh = useCallback(() => void mutate(), [mutate]);

  const header = (
    <Header>
      <Header.LeftItem>
        <Breadcrumbs>
          <Breadcrumbs.Item
            component={
              <BreadcrumbLink
                label={t("app_rail.apps.lite")}
                icon={<CheckSquareOutline className="size-4 text-tertiary" />}
              />
            }
          />
          <Breadcrumbs.Item component={<BreadcrumbLink label={t("lite.home.title")} isLast />} />
        </Breadcrumbs>
      </Header.LeftItem>
      <Header.RightItem>
        <IconButton
          variant="ghost"
          size="md"
          icon={<Icon icon={<RefreshOutline className={isValidating ? "animate-spin" : undefined} />} />}
          aria-label={t("lite.refresh")}
          onClick={refresh}
        />
      </Header.RightItem>
    </Header>
  );

  return (
    <>
      <PageHead title={`${t("app_rail.apps.lite")} - ${t("lite.home.title")}`} />
      <AppHeader header={header} />
      <ContentWrapper>
        <LiteHome workspaceSlug={slug} hasError={!!error} />
      </ContentWrapper>
      <LitePeekOverview onClose={refresh} />
    </>
  );
}

export default observer(LiteHomePage);
