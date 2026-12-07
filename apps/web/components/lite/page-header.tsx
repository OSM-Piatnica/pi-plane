/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { CheckSquareOutline, RefreshOutline } from "@makeplane/propel/icons";
import { Breadcrumbs } from "@plane/blocks/breadcrumb";
import { Header } from "@plane/blocks/layout";
import { useTranslation } from "@plane/i18n";
import { BreadcrumbLink } from "@/components/common/breadcrumb-link";
import { AppHeader } from "@/components/core/app-header";
import { PageHead } from "@/components/core/page-title";
import { LITE_TOUCH_SQUARE_BUTTONS_CLASS } from "@/helpers/lite-mobile";

type Props = {
  /** The page's name, already translated */
  title: string;
  isRefreshing: boolean;
  onRefresh: () => void;
};

/** The header of a Lite page: "My tasks" > page, and a refresh button; also sets the browser tab's title */
export function LitePageHeader(props: Props) {
  const { title, isRefreshing, onRefresh } = props;
  const { t } = useTranslation();
  const appName = t("app_rail.apps.lite");

  return (
    <>
      <PageHead title={`${appName} - ${title}`} />
      <AppHeader
        header={
          <Header>
            <Header.LeftItem>
              <Breadcrumbs>
                <Breadcrumbs.Item
                  component={
                    <BreadcrumbLink label={appName} icon={<CheckSquareOutline className="size-4 text-tertiary" />} />
                  }
                />
                <Breadcrumbs.Item component={<BreadcrumbLink label={title} isLast />} />
              </Breadcrumbs>
            </Header.LeftItem>
            <Header.RightItem>
              <div className={LITE_TOUCH_SQUARE_BUTTONS_CLASS}>
                <IconButton
                  variant="ghost"
                  size="md"
                  icon={<Icon icon={<RefreshOutline className={isRefreshing ? "animate-spin" : undefined} />} />}
                  aria-label={t("lite.refresh")}
                  onClick={onRefresh}
                />
              </div>
            </Header.RightItem>
          </Header>
        }
      />
    </>
  );
}
