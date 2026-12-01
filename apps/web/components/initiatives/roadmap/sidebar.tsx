/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import Link from "next/link";
import { ChevronDownOutline, ChevronRightOutline, HideOutline } from "@makeplane/propel/icons";
import { Logo } from "@plane/blocks/emoji-icon-picker";
import { Row } from "@plane/blocks/layout";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { BLOCK_HEIGHT } from "@/components/gantt-chart/constants";
import { getRoadmapRowHref } from "@/helpers/initiative-roadmap";
import type { TRoadmapRow } from "@/helpers/initiative-roadmap";
import { useInitiative } from "@/hooks/store/use-initiative";
import { useProject } from "@/hooks/store/use-project";
import { useInitiativesTimeLineChart } from "@/hooks/use-timeline-chart";
import { InitiativeIcon } from "../properties";

type Props = {
  workspaceSlug: string;
  blockIds: string[];
};

const RowLabel = observer(function RowLabel(props: { workspaceSlug: string; row: TRoadmapRow }) {
  const { workspaceSlug, row } = props;
  const { t } = useTranslation();
  const { getInitiativeById } = useInitiative();
  const { getProjectById } = useProject();

  if (row.kind === "hidden")
    return (
      // only the number of the projects the person may not see; never their names or dates
      <span className="flex min-w-0 items-center gap-2 text-13 text-tertiary italic">
        <HideOutline className="size-4 shrink-0" />
        <span className="truncate">{t("initiatives.roadmap.hidden_projects", { count: row.hiddenCount ?? 0 })}</span>
      </span>
    );

  const href = getRoadmapRowHref(workspaceSlug, row) ?? "";
  if (row.kind === "project") {
    const project = row.projectId ? getProjectById(row.projectId) : undefined;
    return (
      <Link href={href} className="flex min-w-0 items-center gap-2 text-13 text-secondary" draggable={false}>
        {project?.logo_props && <Logo logo={project.logo_props} size={16} />}
        <span className="truncate">{row.name || t("initiatives.projects.unknown")}</span>
        {row.isArchived && <span className="shrink-0 text-11 text-tertiary">{t("initiatives.projects.archived")}</span>}
      </Link>
    );
  }

  const initiative = getInitiativeById(row.initiativeId);
  return (
    <Link href={href} className="flex min-w-0 items-center gap-2 text-13 font-medium" draggable={false}>
      {initiative && <InitiativeIcon kind={initiative.kind} status={initiative.status} />}
      <span className="truncate">{row.name}</span>
    </Link>
  );
});

/** The rows of the roadmap: goals, their initiatives and the initiatives' projects, each level foldable */
export const InitiativeRoadmapSidebar = observer(function InitiativeRoadmapSidebar(props: Props) {
  const { workspaceSlug, blockIds } = props;
  const { t } = useTranslation();
  const { getRowById, isCollapsed, toggleCollapsed, isBlockActive, updateActiveBlockId } =
    useInitiativesTimeLineChart();

  return (
    <div className="h-full">
      {blockIds.map((rowId) => {
        const row = getRowById(rowId);
        if (!row) return null;
        const isFolded = isCollapsed(row.initiativeId);
        const canFold = (row.kind === "goal" || row.kind === "initiative") && row.childCount > 0;
        return (
          <Row
            key={rowId}
            id={`sidebar-block-${rowId}`}
            className={cn(
              "group flex w-full items-center gap-1 bg-layer-transparent pr-4 hover:bg-layer-transparent-hover",
              { "bg-transparent-hover": isBlockActive(rowId) }
            )}
            style={{ height: `${BLOCK_HEIGHT}px`, paddingLeft: `${row.depth * 20}px` }}
            onMouseEnter={() => updateActiveBlockId(rowId)}
            onMouseLeave={() => updateActiveBlockId(null)}
          >
            <div className="grid size-5 shrink-0 place-items-center">
              {canFold && (
                <button
                  type="button"
                  className="grid size-5 place-items-center rounded-sm text-tertiary hover:bg-layer-transparent-hover"
                  aria-label={t(isFolded ? "initiatives.roadmap.expand" : "initiatives.roadmap.collapse", {
                    name: row.name,
                  })}
                  aria-expanded={!isFolded}
                  onClick={() => toggleCollapsed(row.initiativeId)}
                >
                  {isFolded ? <ChevronRightOutline className="size-3" /> : <ChevronDownOutline className="size-3" />}
                </button>
              )}
            </div>
            <RowLabel workspaceSlug={workspaceSlug} row={row} />
          </Row>
        );
      })}
    </div>
  );
});
