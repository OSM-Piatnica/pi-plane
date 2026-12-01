/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
// plane imports
import { useTranslation } from "@plane/i18n";
import { renderFormattedDate } from "@plane/utils";
import type { TIssue } from "@plane/types";
import { GANTT_TIMELINE_TYPE } from "@plane/types";
// helpers
import { getScheduleAnalysisItem } from "@/helpers/schedule-analysis.helper";
import type { TDateModeHints } from "@/helpers/work-item-date-mode.helper";
import { getDateModeHints } from "@/helpers/work-item-date-mode.helper";
// hooks
import { useProjectState } from "@/hooks/store/use-project-state";
import { useScheduleAnalysis } from "@/hooks/use-schedule-analysis";
import { useTimeLineChart } from "@/hooks/use-timeline-chart";

// grey stripes the other way round from a rolled-up bar (135deg), so the two stay apart
export const EXTERNAL_WAIT_BACKGROUND =
  "repeating-linear-gradient(45deg, rgba(128, 128, 128, 0.45) 0 4px, transparent 4px 9px)";

/**
 * What the bar of a work item shows for its date mode, and the width of the window up to its due date. Nothing of the
 * mode once the work item is completed or cancelled; the latest start only while the schedule analysis is loaded.
 */
export const useGanttDateModeOverlay = (
  issueId: string,
  issue: TIssue | undefined
): { hints: TDateModeHints; dueWindowWidth: number | undefined } => {
  const { getBlockById, getPositionFromDateOnGantt, currentViewData } = useTimeLineChart(GANTT_TIMELINE_TYPE.ISSUE);
  const { getStateById } = useProjectState();
  const { scheduleAnalysis } = useScheduleAnalysis();

  const stateGroup = getStateById(issue?.state_id)?.group;
  const isClosed = stateGroup === "completed" || stateGroup === "cancelled";
  const hints = getDateModeHints(issue, getScheduleAnalysisItem(scheduleAnalysis, issueId), isClosed);
  if (!hints.isStartEstimated || !issue?.target_date || !currentViewData) return { hints, dueWindowWidth: undefined };

  // the window runs from the start of the bar to the end of the due date
  const position = getBlockById(issueId)?.position;
  const dueX = getPositionFromDateOnGantt(issue.target_date, 0);
  if (dueX === undefined || !position) return { hints, dueWindowWidth: undefined };
  return { hints, dueWindowWidth: dueX + currentViewData.data.dayWidth - position.marginLeft };
};

type Props = {
  hints: TDateModeHints;
  /** Width (px) from the start of the bar to the end of the due date, for the window of `deadline_known`. */
  dueWindowWidth: number | undefined;
};

/**
 * What a timeline bar shows for the date mode and the external wait of its work item (SPEC-03):
 * - an external wait is hatched;
 * - start known, finish estimated: the bar fades out towards its end, which carries "?";
 * - due date known, start estimated: a dashed window from the start to the due date, and the latest start.
 */
export const GanttDateModeOverlays = observer(function GanttDateModeOverlays(props: Props) {
  const { hints, dueWindowWidth } = props;
  const { t } = useTranslation();

  return (
    <>
      {hints.isExternalWait && (
        <div
          aria-hidden
          title={t("date_modes.external_wait_bar")}
          className="pointer-events-none absolute inset-0 rounded-sm"
          style={{ backgroundImage: EXTERNAL_WAIT_BACKGROUND }}
          data-testid="gantt-external-wait-bar"
        />
      )}
      {hints.isFinishEstimated && (
        <>
          <div
            aria-hidden
            className="pointer-events-none absolute inset-0 rounded-sm bg-gradient-to-r from-transparent from-50% to-surface-1"
            data-testid="gantt-finish-estimated"
          />
          <span
            title={t("date_modes.finish_unknown_help")}
            className="absolute top-1/2 left-full ml-1 -translate-y-1/2 text-13 font-semibold text-secondary"
          >
            ?
          </span>
        </>
      )}
      {hints.isStartEstimated && (
        <>
          {dueWindowWidth !== undefined && dueWindowWidth > 0 && (
            <div
              aria-hidden
              title={t("date_modes.start_unknown_help")}
              className="pointer-events-none absolute -inset-y-0.5 left-0 rounded-sm border-[1.5px] border-dashed border-accent-strong"
              style={{ width: dueWindowWidth }}
              data-testid="gantt-due-window"
            />
          )}
          <span
            className="absolute top-1/2 right-full mr-1.5 -translate-y-1/2 rounded-sm border border-accent-strong px-1 text-11 font-medium whitespace-nowrap text-accent-primary"
            title={hints.missesDueDate ? t("date_modes.misses_due_date") : t("date_modes.start_unknown_help")}
          >
            {hints.latestStart
              ? t("date_modes.start_unknown_latest", { date: renderFormattedDate(hints.latestStart) ?? "" })
              : t("date_modes.start_unknown")}
          </span>
        </>
      )}
    </>
  );
});
