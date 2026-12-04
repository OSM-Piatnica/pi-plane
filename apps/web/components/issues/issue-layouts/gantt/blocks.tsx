/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * Modified by Okręgowa Spółdzielnia Mleczarska w Piątnicy in 2026.
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { useParams } from "next/navigation";
// plane imports
import { Tooltip } from "@makeplane/propel/components/tooltip";
import { ControlLink } from "@plane/blocks/layout";
import type { TTimelineColorBy } from "@plane/types";
import { GANTT_TIMELINE_TYPE } from "@plane/types";
import { findTotalDaysInRange, generateWorkItemLink } from "@plane/utils";
// components
import { isBlockRolledUp } from "@/components/gantt-chart/views/helpers";
// helpers
import { getGanttBlockShape } from "@/helpers/gantt-block.helper";
import { isWorkItemCritical } from "@/helpers/schedule-analysis.helper";
// hooks
import { useIssueDetail } from "@/hooks/store/use-issue-detail";
import { useIssues } from "@/hooks/store/use-issues";
import { useProject } from "@/hooks/store/use-project";
import { useIssueStoreType } from "@/hooks/use-issue-layout-store";
import useIssuePeekOverviewRedirection from "@/hooks/use-issue-peek-overview-redirection";
import { usePlatformOS } from "@/hooks/use-platform-os";
import { useScheduleAnalysis } from "@/hooks/use-schedule-analysis";
import { useTimeLineChart } from "@/hooks/use-timeline-chart";
import { IssueIdentifier } from "@/components/issues/issue-details/issue-identifier";
import { ProcedureFormChip } from "@/components/issues/procedure-reference/form-chip";
// local imports
import { getBlockViewDetails } from "../utils";
import { GanttBar, GanttPartialDateMarker } from "./block-parts";
import { useGanttDateModeOverlay } from "./date-mode-overlays";
import { GanttMilestoneMarker } from "./milestone-marker";
import { useIssueGanttBarColor } from "./use-issue-gantt-bar-color";
import { useMilestoneMarkerDates } from "./use-milestone-marker-dates";
import type { GanttStoreType } from "./base-gantt-root";

type Props = {
  issueId: string;
  isEpic?: boolean;
};

type TGanttBlockProps = Props & {
  colorBy?: TTimelineColorBy;
};

export const IssueGanttBlock = observer(function IssueGanttBlock(props: TGanttBlockProps) {
  const { issueId, isEpic, colorBy } = props;
  // router
  const { workspaceSlug: routerWorkspaceSlug } = useParams();
  const workspaceSlug = routerWorkspaceSlug?.toString();
  // store hooks
  const {
    issue: { getIssueById },
  } = useIssueDetail();
  // hooks
  const { isMobile } = usePlatformOS();
  const { handleRedirection } = useIssuePeekOverviewRedirection(isEpic);
  const { getBlockById } = useTimeLineChart(GANTT_TIMELINE_TYPE.ISSUE);
  const { isCriticalPathEnabled, scheduleAnalysis } = useScheduleAnalysis();

  // derived values
  const issueDetails = getIssueById(issueId);
  const isRolledUp = isBlockRolledUp(getBlockById(issueId));
  const isCritical = isCriticalPathEnabled && isWorkItemCritical(scheduleAnalysis, issueId);
  const { barColor, backgroundImage } = useIssueGanttBarColor(workspaceSlug, issueDetails, colorBy);

  // the bar spans start to finish; the due date is a separate deadline marker and never part of the bar
  const { blockStyle: baseBlockStyle } = getBlockViewDetails(
    { start_date: issueDetails?.start_date, target_date: issueDetails?.finish_date },
    barColor ?? ""
  );
  // several responsible departments share the bar side by side
  const blockStyle = { ...baseBlockStyle, backgroundImage };

  const handleIssuePeekOverview = () => handleRedirection(workspaceSlug, issueDetails, isMobile);

  const duration = findTotalDaysInRange(issueDetails?.start_date, issueDetails?.finish_date) || 0;

  // date mode and external wait (SPEC-03)
  const { hints: dateModeHints, dueWindowWidth } = useGanttDateModeOverlay(issueId, issueDetails);

  // a milestone is a point in the schedule: a diamond at its finish date, red when that is after its due date
  const milestoneDates = useMilestoneMarkerDates(workspaceSlug, issueDetails, isRolledUp);
  if (milestoneDates) {
    return (
      <GanttMilestoneMarker
        issueId={issueId}
        name={issueDetails?.name}
        dates={milestoneDates}
        color={barColor}
        isMobile={isMobile}
        onOpen={handleIssuePeekOverview}
      />
    );
  }

  const shape = getGanttBlockShape(
    { startDate: issueDetails?.start_date, finishDate: issueDetails?.finish_date },
    isRolledUp
  );
  if (shape === "partial-marker") {
    return (
      <GanttPartialDateMarker
        issueId={issueId}
        issue={issueDetails}
        color={barColor}
        isMobile={isMobile}
        onOpen={handleIssuePeekOverview}
      />
    );
  }

  return (
    <GanttBar
      issueId={issueId}
      issue={issueDetails}
      blockStyle={blockStyle}
      isEpic={isEpic}
      isRolledUp={isRolledUp}
      isCritical={isCritical}
      dateModeHints={dateModeHints}
      dueWindowWidth={dueWindowWidth}
      durationDays={duration}
      workspaceSlug={workspaceSlug}
      onOpen={handleIssuePeekOverview}
    />
  );
});

// rendering issues on gantt sidebar
export const IssueGanttSidebarBlock = observer(function IssueGanttSidebarBlock(props: Props) {
  const { issueId, isEpic = false } = props;
  // router
  const { workspaceSlug: routerWorkspaceSlug } = useParams();
  const workspaceSlug = routerWorkspaceSlug?.toString();
  // store hooks
  const {
    issue: { getIssueById },
  } = useIssueDetail();
  const { isMobile } = usePlatformOS();
  const storeType = useIssueStoreType() as GanttStoreType;
  const { issuesFilter } = useIssues(storeType);
  const { getProjectIdentifierById } = useProject();

  // handlers
  const { handleRedirection } = useIssuePeekOverviewRedirection(isEpic);

  // derived values
  const issueDetails = getIssueById(issueId);
  const projectIdentifier = getProjectIdentifierById(issueDetails?.project_id);

  const handleIssuePeekOverview = (e: any) => {
    e.stopPropagation(true);
    e.preventDefault();
    handleRedirection(workspaceSlug, issueDetails, isMobile);
  };

  const workItemLink = generateWorkItemLink({
    workspaceSlug,
    projectId: issueDetails?.project_id,
    issueId,
    projectIdentifier,
    sequenceId: issueDetails?.sequence_id,
    isEpic,
  });

  return (
    <ControlLink
      id={`issue-${issueId}`}
      href={workItemLink}
      onClick={handleIssuePeekOverview}
      className="line-clamp-1 w-full cursor-pointer text-13 text-primary"
      disabled={!!issueDetails?.tempId}
    >
      <div className="relative flex h-full w-full cursor-pointer items-center gap-2">
        {issueDetails?.project_id && (
          <IssueIdentifier
            issueId={issueDetails.id}
            projectId={issueDetails.project_id}
            size="xs"
            variant="tertiary"
            displayProperties={issuesFilter?.issueFilters?.displayProperties}
          />
        )}
        <Tooltip label={issueDetails?.name ?? ""} layout="stacked" disabled={isMobile}>
          <span className="flex-grow truncate text-13 font-medium">{issueDetails?.name}</span>
        </Tooltip>
        <ProcedureFormChip workspaceSlug={workspaceSlug} projectId={issueDetails?.project_id} issueId={issueId} />
      </div>
    </ControlLink>
  );
});
