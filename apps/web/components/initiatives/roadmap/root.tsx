/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useLayoutEffect } from "react";
import { observer } from "mobx-react";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { GANTT_TIMELINE_TYPE } from "@plane/types";
import type { IBlockUpdateDependencyData, TInitiativeFormData } from "@plane/types";
import { GanttChartRoot } from "@/components/gantt-chart";
import { TimeLineTypeContext } from "@/components/gantt-chart/contexts";
import { isRoadmapRowEditable } from "@/helpers/initiative-roadmap";
import { canReadInitiatives, getInitiativeErrorMessage } from "@/helpers/initiatives";
import { useInitiative } from "@/hooks/store/use-initiative";
import { useUserPermissions } from "@/hooks/store/user";
import { useInitiativesTimeLineChart } from "@/hooks/use-timeline-chart";
import { InitiativeRoadmapBlock } from "./block";
import { InitiativeRoadmapSidebar } from "./sidebar";

type Props = {
  workspaceSlug: string;
};

/**
 * Goals, initiatives and their projects on a time axis (`docs/initiatives.md`, "Roadmap"). The bars of goals and
 * initiatives can be moved and resized, which changes their own dates; project bars are read only.
 */
export const InitiativeRoadmap = observer(function InitiativeRoadmap(props: Props) {
  const { workspaceSlug } = props;
  const { t } = useTranslation();
  const { rowIds, getRowById, initGantt } = useInitiativesTimeLineChart();
  const { updateInitiative } = useInitiative();
  const { getWorkspaceRoleByWorkspaceSlug } = useUserPermissions();
  // the people of the app change dates in the list as well; the API has the last word
  const canEdit = canReadInitiatives(getWorkspaceRoleByWorkspaceSlug(workspaceSlug));

  // before the chart sets its rows (a child's effect runs before its parent's, a layout effect before both)
  useLayoutEffect(() => {
    initGantt();
  }, [initGantt]);

  const isEditable = (rowId: string) => canEdit && isRoadmapRowEditable(getRowById(rowId));

  const updateBlockDates = async (updates: IBlockUpdateDependencyData[]) => {
    await Promise.all(
      updates.map(async (update) => {
        const row = getRowById(update.id);
        if (!row || !isRoadmapRowEditable(row)) return;
        const data: TInitiativeFormData = {};
        if (update.start_date) data.start_date = update.start_date;
        if (update.target_date) data.target_date = update.target_date;
        try {
          await updateInitiative(workspaceSlug, row.initiativeId, data);
        } catch (error) {
          setToast({ type: "error", title: t("toast.error"), message: getInitiativeErrorMessage(error, t) });
        }
      })
    );
  };

  return (
    <TimeLineTypeContext.Provider value={GANTT_TIMELINE_TYPE.INITIATIVE}>
      <GanttChartRoot
        border={false}
        title={t("initiatives.roadmap.chart_title")}
        loaderTitle={t("initiatives.title")}
        blockIds={rowIds}
        blockUpdateHandler={() => {}}
        sidebarToRender={(sidebarProps: { blockIds: string[] }) => (
          <InitiativeRoadmapSidebar workspaceSlug={workspaceSlug} blockIds={sidebarProps.blockIds} />
        )}
        blockToRender={(data: { id: string }) => (
          <InitiativeRoadmapBlock workspaceSlug={workspaceSlug} rowId={data.id} />
        )}
        enableBlockLeftResize={isEditable}
        enableBlockRightResize={isEditable}
        enableBlockMove={isEditable}
        updateBlockDates={updateBlockDates}
        showAllBlocks
      />
    </TimeLineTypeContext.Provider>
  );
});
