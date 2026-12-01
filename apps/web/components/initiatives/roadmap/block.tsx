/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { Tooltip } from "@makeplane/propel/components/tooltip";
import { INITIATIVE_STATUSES } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import { SIDEBAR_WIDTH_VAR } from "@/components/gantt-chart/constants";
import { getBlockChartDates, isBlockRolledUp } from "@/components/gantt-chart/views/helpers";
import { getBlockViewDetails } from "@/components/issues/issue-layouts/utils";
import { useInitiative } from "@/hooks/store/use-initiative";
import { useAppRouter } from "@/hooks/use-app-router";
import { useLocalizedDates } from "@/hooks/use-localized-dates";
import { usePlatformOS } from "@/hooks/use-platform-os";
import { useInitiativesTimeLineChart } from "@/hooks/use-timeline-chart";
import { getRoadmapRowHref } from "@/helpers/initiative-roadmap";

/** Projects are drawn in one neutral colour, so the initiatives above them stand out */
const PROJECT_BAR_COLOR = "#94a3b8";

type Props = {
  workspaceSlug: string;
  rowId: string;
};

/** The bar of a goal, an initiative or a project on the roadmap; a click opens it */
export const InitiativeRoadmapBlock = observer(function InitiativeRoadmapBlock(props: Props) {
  const { workspaceSlug, rowId } = props;
  const { t } = useTranslation();
  const { formatDate } = useLocalizedDates();
  const { isMobile } = usePlatformOS();
  const router = useAppRouter();
  const { getRowById, getBlockById } = useInitiativesTimeLineChart();
  const { getInitiativeById } = useInitiative();

  const row = getRowById(rowId);
  const block = getBlockById(rowId);
  if (!row || !block) return null;

  const initiative = row.kind === "goal" || row.kind === "initiative" ? getInitiativeById(row.initiativeId) : undefined;
  const color = initiative
    ? initiative.color || (INITIATIVE_STATUSES.find((option) => option.key === initiative.status)?.color ?? "")
    : PROJECT_BAR_COLOR;
  const isRolledUp = isBlockRolledUp(block);
  const { message, blockStyle } = getBlockViewDetails(getBlockChartDates(block), color, { t, formatDate });
  const name = row.name || t("initiatives.projects.unknown");
  const href = getRoadmapRowHref(workspaceSlug, row);

  return (
    <Tooltip label={`${name}: ${message ?? ""}`} layout="stacked" align="start" disabled={isMobile}>
      <button
        type="button"
        className="relative flex h-full w-full cursor-pointer items-center rounded-sm text-left"
        style={blockStyle}
        onClick={() => href && router.push(href)}
      >
        <div className="absolute top-0 left-0 h-full w-full bg-surface-1/50" />
        {isRolledUp && (
          // hatched like a rolled-up bar in project plans: a side of it comes from the rows below
          <div
            aria-hidden
            title={t("initiatives.roadmap.rolled_up_bar")}
            className="absolute top-0 left-0 h-full w-full rounded-sm border border-dashed border-strong"
            style={{
              backgroundImage:
                "repeating-linear-gradient(135deg, transparent 0 5px, rgba(128, 128, 128, 0.28) 5px 10px)",
            }}
          />
        )}
        <div
          className="sticky w-auto truncate overflow-hidden px-2.5 py-1 text-13 text-primary"
          style={{ left: SIDEBAR_WIDTH_VAR }}
        >
          {name}
        </div>
      </button>
    </Tooltip>
  );
});
