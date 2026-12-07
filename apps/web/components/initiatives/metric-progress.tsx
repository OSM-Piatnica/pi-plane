/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { LinearProgress } from "@makeplane/propel/components/linear-progress";
import { useTranslation } from "@plane/i18n";
import type { TInitiative } from "@plane/types";
import { formatMetricValue, getMetricPercentage, hasMetricProgress } from "@/helpers/initiatives";

/**
 * The target metric of a goal or an initiative: its own figure, entered by hand, shown next to the work
 * progress and never added into it.
 */
export function InitiativeMetricProgress(props: { initiative: TInitiative }) {
  const { initiative } = props;
  const { t, currentLocale } = useTranslation();
  const percentage = getMetricPercentage(initiative);
  const progress = initiative.metric_progress;
  const unit = initiative.metric_unit;
  return (
    <div className="flex flex-col gap-1.5">
      <div className="flex items-center justify-between gap-2 text-13">
        <span className="font-medium text-primary">{initiative.metric_name}</span>
        <span className="text-tertiary">
          {formatMetricValue(initiative.metric_current, unit, currentLocale)}
          {" / "}
          {formatMetricValue(initiative.metric_target, unit, currentLocale)}
        </span>
      </div>
      {hasMetricProgress(initiative) && percentage !== undefined ? (
        <LinearProgress
          value={percentage}
          size="md"
          variant={progress?.reached ? "success" : "brand"}
          aria-label={initiative.metric_name}
        />
      ) : (
        <span className="text-12 text-tertiary">{t("initiatives.metric.no_figure")}</span>
      )}
      <div className="flex flex-wrap items-center justify-between gap-2 text-12 text-tertiary">
        <span>
          {t("initiatives.metric.range", {
            start: formatMetricValue(initiative.metric_start, unit, currentLocale),
            target: formatMetricValue(initiative.metric_target, unit, currentLocale),
          })}
        </span>
        {progress?.reached && <span className="text-success-primary">{t("initiatives.metric.reached")}</span>}
        {progress && !progress.reached && percentage !== undefined && (
          <span>{t("initiatives.metric.percent", { percentage })}</span>
        )}
        {progress?.direction === "down" && <span>{t("initiatives.metric.goes_down")}</span>}
      </div>
    </div>
  );
}
