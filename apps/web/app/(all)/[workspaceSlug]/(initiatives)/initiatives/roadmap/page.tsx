/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { useParams } from "next/navigation";
import useSWR from "swr";
import { InitiativeOutline, TimelineOutline } from "@makeplane/propel/icons";
import { Breadcrumbs } from "@plane/blocks/breadcrumb";
import { Header } from "@plane/blocks/layout";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { AppEmptyState } from "@/components/app-rail/app-empty-state";
import { BreadcrumbLink } from "@/components/common/breadcrumb-link";
import { AppHeader } from "@/components/core/app-header";
import { ContentWrapper } from "@/components/core/content-wrapper";
import { PageHead } from "@/components/core/page-title";
import { InitiativeRoadmap } from "@/components/initiatives/roadmap/root";
import { useInitiative } from "@/hooks/store/use-initiative";
import { useProject } from "@/hooks/store/use-project";

/** The roadmap of the Initiatives app: goals, initiatives and their projects on a time axis */
function InitiativesRoadmapPage() {
  const { t } = useTranslation();
  const { workspaceSlug } = useParams();
  const slug = workspaceSlug?.toString() ?? "";
  const { tree, isListLoaded } = useInitiative();
  const { fetchProjects } = useProject();
  // the projects' dates come with the project list; the same request as the Projects page
  useSWR(slug ? `WORKSPACE_PROJECTS_${slug}` : null, slug ? () => fetchProjects(slug) : null, {
    revalidateIfStale: false,
    revalidateOnFocus: false,
  });

  const header = (
    <Header>
      <Header.LeftItem>
        <Breadcrumbs>
          <Breadcrumbs.Item
            component={
              <BreadcrumbLink
                href={`/${slug}/initiatives/`}
                label={t("initiatives.title")}
                icon={<InitiativeOutline className="size-4 text-tertiary" />}
              />
            }
          />
          <Breadcrumbs.Item
            component={
              <BreadcrumbLink
                label={t("initiatives.roadmap.title")}
                icon={<TimelineOutline className="size-4 text-tertiary" />}
              />
            }
          />
        </Breadcrumbs>
      </Header.LeftItem>
    </Header>
  );

  return (
    <>
      <PageHead title={t("initiatives.roadmap.title")} />
      <AppHeader header={header} />
      {isListLoaded && tree.length > 0 ? (
        // the chart scrolls on its own, so it gets a box of fixed height rather than the scrolling content wrapper
        <div className="relative size-full overflow-hidden">
          <InitiativeRoadmap workspaceSlug={slug} />
        </div>
      ) : (
        <ContentWrapper>
          {!isListLoaded ? (
            <Loader className="flex flex-col gap-2 p-6">
              <Loader.Item height="40px" />
              <Loader.Item height="40px" />
              <Loader.Item height="40px" />
            </Loader>
          ) : (
            <div className="grid size-full place-items-center p-6">
              <AppEmptyState
                title={t("initiatives.roadmap_empty.title")}
                description={t("initiatives.roadmap_empty.description")}
                action={{ label: t("initiatives.all"), href: `/${slug}/initiatives/` }}
              />
            </div>
          )}
        </ContentWrapper>
      )}
    </>
  );
}

export default observer(InitiativesRoadmapPage);
