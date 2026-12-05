/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { Button } from "@makeplane/propel/components/button";
import { useTranslation } from "@plane/i18n";
import type { TInitiative } from "@plane/types";
import { InitiativeMetricForm } from "./metric-form";
import { InitiativeMetricProgress } from "./metric-progress";
import { useInitiativeMetricForm } from "./use-metric-form";

type Props = {
  workspaceSlug: string;
  initiative: TInitiative;
};

/** The metric of a goal or an initiative on its detail page: the figure, and a form to set, change or remove it */
export const InitiativeMetricSection = observer(function InitiativeMetricSection(props: Props) {
  const { workspaceSlug, initiative } = props;
  const { t } = useTranslation();
  const form = useInitiativeMetricForm({ workspaceSlug, initiative });
  const { draft, hasMetric } = form;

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
            onClick={form.open}
          />
        )}
      </div>
      {draft ? (
        <InitiativeMetricForm
          draft={draft}
          parsed={form.parsed}
          hasMetric={hasMetric}
          isSaving={form.isSaving}
          numbersAreValid={form.numbersAreValid}
          nameIsMissing={form.nameIsMissing}
          onChange={form.setDraft}
          onSubmit={form.save}
          onRemove={form.remove}
          onCancel={form.close}
        />
      ) : hasMetric ? (
        <InitiativeMetricProgress initiative={initiative} />
      ) : (
        <p className="text-13 text-tertiary">{t("initiatives.metric.empty")}</p>
      )}
    </section>
  );
});
