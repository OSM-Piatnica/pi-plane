/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
// plane imports
import { useTranslation } from "@plane/i18n";
import { renderFormattedDate } from "@plane/utils";
// helpers
import type { TDateModeHints } from "@/helpers/work-item-date-mode.helper";

// grey stripes the other way round from a rolled-up bar (135deg), so the two stay apart
export const EXTERNAL_WAIT_BACKGROUND =
  "repeating-linear-gradient(45deg, rgba(128, 128, 128, 0.45) 0 4px, transparent 4px 9px)";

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
