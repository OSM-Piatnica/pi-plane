/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
// plane imports
import { Popover, PopoverContent, PopoverTrigger } from "@makeplane/propel/components/popover";
import { Tooltip } from "@makeplane/propel/components/tooltip";
import { useTranslation } from "@plane/i18n";
import type { TIssue } from "@plane/types";
// components
import { AcceptanceBarLabel } from "@/components/acceptance";
import { getTimelineDatesText } from "@/components/gantt-chart/blocks/due-marker";
import { SIDEBAR_WIDTH_VAR } from "@/components/gantt-chart/constants";
import { IssueStats } from "@/components/issues/issue-layouts/issue-stats";
// helpers
import { getPartialMarkerSide, showEpicProgressText } from "@/helpers/gantt-block.helper";
import type { TDateModeHints } from "@/helpers/work-item-date-mode.helper";
// local imports
import { WorkItemPreviewCard } from "../../preview-card";
import { GanttDateModeOverlays } from "./date-mode-overlays";

type TPartialMarkerProps = {
  issueId: string;
  issue: TIssue | undefined;
  color: string | undefined;
  isMobile: boolean;
  onOpen: () => void;
};

/** Only a start or only a finish: a labeled marker, never a bar with an invented end. */
export const GanttPartialDateMarker = observer(function GanttPartialDateMarker(props: TPartialMarkerProps) {
  const { issueId, issue, color, isMobile, onOpen } = props;
  const { t } = useTranslation();
  const side = getPartialMarkerSide(issue?.start_date);
  const hasStart = side === "start-only";
  return (
    <Tooltip
      disabled={isMobile}
      layout="stacked"
      label={getTimelineDatesText(
        {
          start: issue?.start_date,
          finish: issue?.finish_date,
          due: issue?.target_date,
        },
        t
      )}
    >
      <div
        id={`issue-${issueId}`}
        className="relative flex h-full w-full cursor-pointer items-center justify-center"
        // oxlint-disable-next-line prefer-tag-over-role -- the marker holds block content a <button> cannot contain
        role="button"
        tabIndex={0}
        onClick={onOpen}
        onKeyDown={(e) => {
          if (e.key === "Enter" || e.key === " ") onOpen();
        }}
      >
        <div className="h-3.5 w-3.5 rotate-45 rounded-xs" style={{ backgroundColor: color }} />
        <div
          className={`absolute flex max-w-[260px] items-center gap-1 truncate text-13 whitespace-nowrap text-primary ${
            hasStart ? "left-full pl-2" : "right-full pr-2"
          }`}
        >
          <span className="rounded-sm bg-layer-1 px-1 text-11 font-medium text-secondary">
            {hasStart ? t("issue.dates.timeline.start_only") : t("issue.dates.timeline.finish_only")}
          </span>
          <span className="truncate">{issue?.name}</span>
        </div>
      </div>
    </Tooltip>
  );
});

/** Hatched like a rolled-up bar in project plans: the dates come from the work items below. */
const RolledUpHatch = observer(function RolledUpHatch() {
  const { t } = useTranslation();
  return (
    <div
      aria-hidden
      title={t("timeline_rollup.rolled_up_bar")}
      className="absolute top-0 left-0 h-full w-full rounded-sm border border-dashed border-strong"
      style={{
        backgroundImage: "repeating-linear-gradient(135deg, transparent 0 5px, rgba(128, 128, 128, 0.28) 5px 10px)",
      }}
    />
  );
});

/** On the critical path: a delay of this work item moves the end of the project. */
const CriticalBarOutline = observer(function CriticalBarOutline() {
  const { t } = useTranslation();
  return (
    <div
      title={t("schedule_analysis.critical_bar")}
      className="pointer-events-none absolute -inset-px rounded-sm border-2 border-danger-strong"
      data-testid="gantt-critical-bar"
    />
  );
});

type TBarProps = {
  issueId: string;
  issue: TIssue | undefined;
  blockStyle: React.CSSProperties;
  isEpic: boolean | undefined;
  isRolledUp: boolean;
  isCritical: boolean;
  dateModeHints: TDateModeHints;
  dueWindowWidth: number | undefined;
  durationDays: number;
  workspaceSlug: string;
  onOpen: () => void;
};

/** The bar of a work item with the overlays of its rollup, date mode, critical path and acceptance. */
export const GanttBar = observer(function GanttBar(props: TBarProps) {
  const {
    issueId,
    issue,
    blockStyle,
    isEpic,
    isRolledUp,
    isCritical,
    dateModeHints,
    dueWindowWidth,
    durationDays,
    workspaceSlug,
    onOpen,
  } = props;
  return (
    <Popover>
      <PopoverTrigger
        openOnHover
        delay={100}
        render={
          // react-doctor-disable-next-line click-events-have-key-events, no-static-element-interactions -- render target of PopoverTrigger, which supplies the interactive role, focus and keyboard handling
          <div // oxlint-disable-line jsx-a11y/click-events-have-key-events, jsx-a11y/no-static-element-interactions -- same reason
            id={`issue-${issueId}`}
            className="space-between relative flex h-full w-full cursor-pointer items-center rounded-sm"
            style={blockStyle}
            onClick={onOpen}
          >
            <div className="absolute top-0 left-0 h-full w-full bg-surface-1/50" />
            {isRolledUp && <RolledUpHatch />}
            <GanttDateModeOverlays hints={dateModeHints} dueWindowWidth={dueWindowWidth} />
            {isCritical && <CriticalBarOutline />}
            <div
              className="sticky w-auto flex-1 truncate overflow-hidden px-2.5 py-1 text-13 text-primary"
              style={{ left: SIDEBAR_WIDTH_VAR }}
            >
              {issue?.name}
            </div>
            <AcceptanceBarLabel
              workspaceSlug={workspaceSlug}
              projectId={issue?.project_id ?? undefined}
              issueId={issueId}
            />
            {isEpic && (
              <IssueStats
                issueId={issueId}
                className="sticky mx-2 w-auto flex-shrink-0 justify-end truncate overflow-hidden font-medium text-primary"
                showProgressText={showEpicProgressText(durationDays)}
              />
            )}
          </div>
        }
      />
      <PopoverContent side="bottom" align="start" sideOffset={8}>
        {issue && issue?.project_id && (
          <WorkItemPreviewCard
            projectId={issue.project_id}
            stateDetails={{
              id: issue.state_id ?? undefined,
            }}
            workItem={issue}
          />
        )}
      </PopoverContent>
    </Popover>
  );
});
