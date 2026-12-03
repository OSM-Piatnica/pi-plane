/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import { observer } from "mobx-react";
import { Button } from "@makeplane/propel/components/button";
import { Input } from "@makeplane/propel/components/input";
import { LinearProgress } from "@makeplane/propel/components/linear-progress";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import type { TInitiative, TInitiativeFormData } from "@plane/types";
import {
  formatMetricValue,
  getInitiativeErrorMessage,
  getMetricPercentage,
  hasMetricProgress,
  metricValueToInput,
  parseMetricInput,
} from "@/helpers/initiatives";
import { useInitiative } from "@/hooks/store/use-initiative";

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

type TDraft = { name: string; unit: string; start: string; target: string; current: string };

const toDraft = (initiative: TInitiative): TDraft => ({
  name: initiative.metric_name,
  unit: initiative.metric_unit,
  start: metricValueToInput(initiative.metric_start),
  target: metricValueToInput(initiative.metric_target),
  current: metricValueToInput(initiative.metric_current),
});

function MetricField(props: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  inputMode?: "decimal";
  maxLength?: number;
  placeholder?: string;
  invalid?: boolean;
}) {
  const { label, value, onChange, inputMode, maxLength, placeholder, invalid } = props;
  return (
    <label className="flex flex-col gap-1 text-12 text-tertiary">
      {label}
      <Input
        size="md"
        type="text"
        inputMode={inputMode}
        maxLength={maxLength}
        value={value}
        placeholder={placeholder}
        aria-invalid={invalid}
        onChange={(event) => onChange(event.target.value)}
      />
    </label>
  );
}

/** The metric of a goal or an initiative on its detail page: the figure, and a form to set, change or remove it */
export const InitiativeMetricSection = observer(function InitiativeMetricSection(props: {
  workspaceSlug: string;
  initiative: TInitiative;
}) {
  const { workspaceSlug, initiative } = props;
  const { t } = useTranslation();
  const { updateInitiative } = useInitiative();
  const [draft, setDraft] = useState<TDraft | undefined>(undefined);
  const [isSaving, setIsSaving] = useState(false);
  const hasMetric = !!initiative.metric_name;

  const parsed = draft
    ? {
        start: parseMetricInput(draft.start),
        target: parseMetricInput(draft.target),
        current: parseMetricInput(draft.current),
      }
    : undefined;
  const hasValue =
    !!parsed && [parsed.start, parsed.target, parsed.current].some((input) => input.valid && input.value !== null);
  const numbersAreValid = !!parsed && parsed.start.valid && parsed.target.valid && parsed.current.valid;
  // the API wants a name as soon as there is a value
  const nameIsMissing = !!draft && !draft.name.trim() && hasValue;

  const send = async (data: TInitiativeFormData) => {
    setIsSaving(true);
    try {
      await updateInitiative(workspaceSlug, initiative.id, data);
      setDraft(undefined);
    } catch (error) {
      setToast({ type: "error", title: t("toast.error"), message: getInitiativeErrorMessage(error, t) });
    } finally {
      setIsSaving(false);
    }
  };

  const save = () => {
    if (!draft || !parsed?.start.valid || !parsed.target.valid || !parsed.current.valid || nameIsMissing) return;
    void send({
      metric_name: draft.name.trim(),
      metric_unit: draft.unit.trim(),
      metric_start: parsed.start.value,
      metric_target: parsed.target.value,
      metric_current: parsed.current.value,
    });
  };

  const remove = () =>
    void send({ metric_name: "", metric_unit: "", metric_start: null, metric_target: null, metric_current: null });

  return (
    <section className="flex flex-col gap-3 rounded-md border border-subtle p-4">
      <div className="flex items-center justify-between gap-2">
        <h3 className="text-14 font-medium text-primary">{t("initiatives.metric.title")}</h3>
        {!draft && (
          <Button
            variant="secondary"
            size="sm"
            stretch="auto"
            label={hasMetric ? t("initiatives.metric.edit") : t("initiatives.metric.add")}
            onClick={() => setDraft(toDraft(initiative))}
          />
        )}
      </div>
      {draft ? (
        <form
          className="flex flex-col gap-3"
          onSubmit={(event) => {
            event.preventDefault();
            save();
          }}
        >
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-[1fr_8rem]">
            <MetricField
              label={t("initiatives.metric.name")}
              value={draft.name}
              maxLength={255}
              placeholder={t("initiatives.metric.name_placeholder")}
              invalid={nameIsMissing}
              onChange={(name) => setDraft({ ...draft, name })}
            />
            <MetricField
              label={t("initiatives.metric.unit")}
              value={draft.unit}
              maxLength={32}
              onChange={(unit) => setDraft({ ...draft, unit })}
            />
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <MetricField
              label={t("initiatives.metric.start")}
              value={draft.start}
              inputMode="decimal"
              invalid={!parsed?.start.valid}
              onChange={(start) => setDraft({ ...draft, start })}
            />
            <MetricField
              label={t("initiatives.metric.target")}
              value={draft.target}
              inputMode="decimal"
              invalid={!parsed?.target.valid}
              onChange={(target) => setDraft({ ...draft, target })}
            />
            <MetricField
              label={t("initiatives.metric.current")}
              value={draft.current}
              inputMode="decimal"
              invalid={!parsed?.current.valid}
              onChange={(current) => setDraft({ ...draft, current })}
            />
          </div>
          {!numbersAreValid && <p className="text-12 text-danger-primary">{t("initiatives.metric.invalid_number")}</p>}
          {nameIsMissing && <p className="text-12 text-danger-primary">{t("initiatives.metric.name_required")}</p>}
          <div className="flex items-center justify-between gap-2">
            {hasMetric ? (
              <Button
                variant="ghost"
                size="sm"
                stretch="auto"
                type="button"
                disabled={isSaving}
                label={t("initiatives.metric.remove")}
                onClick={remove}
              />
            ) : (
              <span />
            )}
            <div className="flex items-center gap-2">
              <Button
                variant="secondary"
                size="sm"
                stretch="auto"
                type="button"
                label={t("initiatives.metric.cancel")}
                onClick={() => setDraft(undefined)}
              />
              <Button
                variant="primary"
                size="sm"
                stretch="auto"
                type="submit"
                loading={isSaving}
                disabled={!numbersAreValid || nameIsMissing}
                label={t("initiatives.metric.save")}
              />
            </div>
          </div>
        </form>
      ) : hasMetric ? (
        <InitiativeMetricProgress initiative={initiative} />
      ) : (
        <p className="text-13 text-tertiary">{t("initiatives.metric.empty")}</p>
      )}
    </section>
  );
});
