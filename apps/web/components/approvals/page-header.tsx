/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { ReactNode } from "react";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { ApproverOutline, RefreshOutline } from "@makeplane/propel/icons";
import { Breadcrumbs } from "@plane/blocks/breadcrumb";
import { Header } from "@plane/blocks/layout";
import { useTranslation } from "@plane/i18n";
import { BreadcrumbLink } from "@/components/common/breadcrumb-link";
import { AppHeader } from "@/components/core/app-header";
import { PageHead } from "@/components/core/page-title";

type Props = {
  /** The page's name, already translated */
  title: string;
  /** Where "Approvals" in the breadcrumb leads */
  appHref: string;
  isRefreshing: boolean;
  onRefresh: () => void;
  /** More buttons, before the refresh button */
  actions?: ReactNode;
};

/** The header of an Approvals page: "Approvals" > page, the actions of the page and a refresh button */
export function ApprovalsPageHeader(props: Props) {
  const { title, appHref, isRefreshing, onRefresh, actions } = props;
  const { t } = useTranslation();
  const appName = t("app_rail.apps.approvals");
  const appLink = (
    <BreadcrumbLink
      label={appName}
      href={appHref}
      icon={<ApproverOutline className="size-4 text-tertiary" />}
    />
  );

  return (
    <>
      <PageHead title={`${appName} - ${title}`} />
      <AppHeader
        header={
          <Header>
            <Header.LeftItem>
              <Breadcrumbs>
                <Breadcrumbs.Item component={appLink} />
                <Breadcrumbs.Item component={<BreadcrumbLink label={title} isLast />} />
              </Breadcrumbs>
            </Header.LeftItem>
            <Header.RightItem>
              {actions}
              <IconButton
                variant="ghost"
                size="md"
                icon={<Icon icon={<RefreshOutline className={isRefreshing ? "animate-spin" : undefined} />} />}
                aria-label={t("approvals_app.refresh")}
                onClick={onRefresh}
              />
            </Header.RightItem>
          </Header>
        }
      />
    </>
  );
}
