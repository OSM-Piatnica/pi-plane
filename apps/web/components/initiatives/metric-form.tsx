/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { Button } from "@makeplane/propel/components/button";
import { Input } from "@makeplane/propel/components/input";
import { useTranslation } from "@plane/i18n";
import type { TMetricDraft, TMetricParsed } from "./use-metric-form";

type TFieldProps = {
  label: string;
  value: string;
  onChange: (value: string) => void;
  inputMode?: "decimal";
  maxLength?: number;
  placeholder?: string;
  invalid?: boolean;
};

function MetricField(props: TFieldProps) {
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

type Props = {
  draft: TMetricDraft;
  parsed: TMetricParsed | undefined;
  /** Whether the goal or initiative already has a metric, which can then be removed */
  hasMetric: boolean;
  isSaving: boolean;
  numbersAreValid: boolean;
  nameIsMissing: boolean;
  onChange: (draft: TMetricDraft) => void;
  onSubmit: () => void;
  onRemove: () => void;
  onCancel: () => void;
};

/** The form of the metric: name and unit, the three numbers, what is wrong with them, and remove, cancel and save */
export function InitiativeMetricForm(props: Props) {
  const { draft, parsed, hasMetric, isSaving, numbersAreValid, nameIsMissing, onChange, onSubmit, onRemove, onCancel } =
    props;
  const { t } = useTranslation();

  return (
    <form
      className="flex flex-col gap-3"
      onSubmit={(event) => {
        event.preventDefault();
        onSubmit();
      }}
    >
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-[1fr_8rem]">
        <MetricField
          label={t("initiatives.metric.name")}
          value={draft.name}
          maxLength={255}
          placeholder={t("initiatives.metric.name_placeholder")}
          invalid={nameIsMissing}
          onChange={(name) => onChange({ ...draft, name })}
        />
        <MetricField
          label={t("initiatives.metric.unit")}
          value={draft.unit}
          maxLength={32}
          onChange={(unit) => onChange({ ...draft, unit })}
        />
      </div>
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <MetricField
          label={t("initiatives.metric.start")}
          value={draft.start}
          inputMode="decimal"
          invalid={!parsed?.start.valid}
          onChange={(start) => onChange({ ...draft, start })}
        />
        <MetricField
          label={t("initiatives.metric.target")}
          value={draft.target}
          inputMode="decimal"
          invalid={!parsed?.target.valid}
          onChange={(target) => onChange({ ...draft, target })}
        />
        <MetricField
          label={t("initiatives.metric.current")}
          value={draft.current}
          inputMode="decimal"
          invalid={!parsed?.current.valid}
          onChange={(current) => onChange({ ...draft, current })}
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
            onClick={onRemove}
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
            onClick={onCancel}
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
  );
}
