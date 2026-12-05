/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import type { TInitiative, TInitiativeFormData } from "@plane/types";
import { getInitiativeErrorMessage, metricValueToInput, parseMetricInput } from "@/helpers/initiatives";
import { useInitiative } from "@/hooks/store/use-initiative";

/** What the person has typed in the metric form, as text */
export type TMetricDraft = { name: string; unit: string; start: string; target: string; current: string };

/** The three numbers of a draft after parsing, each with whether the text was a valid number */
export type TMetricParsed = {
  start: ReturnType<typeof parseMetricInput>;
  target: ReturnType<typeof parseMetricInput>;
  current: ReturnType<typeof parseMetricInput>;
};

const toDraft = (initiative: TInitiative): TMetricDraft => ({
  name: initiative.metric_name,
  unit: initiative.metric_unit,
  start: metricValueToInput(initiative.metric_start),
  target: metricValueToInput(initiative.metric_target),
  current: metricValueToInput(initiative.metric_current),
});

const parseDraft = (draft: TMetricDraft): TMetricParsed => ({
  start: parseMetricInput(draft.start),
  target: parseMetricInput(draft.target),
  current: parseMetricInput(draft.current),
});

type TArgs = { workspaceSlug: string; initiative: TInitiative };

/**
 * The state of editing the metric of a goal or an initiative: the draft, what is wrong with it, and `save` and
 * `remove`, which send it to the API. The form is closed (no draft) until `open` is called.
 */
export function useInitiativeMetricForm(args: TArgs) {
  const { workspaceSlug, initiative } = args;
  const { t } = useTranslation();
  const { updateInitiative } = useInitiative();
  const [draft, setDraft] = useState<TMetricDraft | undefined>(undefined);
  const [isSaving, setIsSaving] = useState(false);

  const parsed = draft ? parseDraft(draft) : undefined;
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

  return {
    draft,
    setDraft,
    parsed,
    isSaving,
    numbersAreValid,
    nameIsMissing,
    hasMetric: !!initiative.metric_name,
    open: () => setDraft(toDraft(initiative)),
    close: () => setDraft(undefined),
    save,
    remove,
  };
}
