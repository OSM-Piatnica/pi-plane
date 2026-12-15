/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { Button } from "@makeplane/propel/components/button";
import {
  Dialog,
  DialogActions,
  DialogBody,
  DialogContent,
  DialogHeader,
  DialogHeading,
  DialogMain,
  DialogTitle,
} from "@makeplane/propel/components/dialog";
import { useTranslation } from "@plane/i18n";
import { useLocalizedDates } from "@/hooks/use-localized-dates";
import type { TApprovalStep } from "@plane/types";

type TProps = {
  /** The steps the person may approve now. */
  steps: TApprovalStep[];
  busyStepId?: string;
  onClose: () => void;
  onApprove: (stepId: string) => void;
};

/** "Choose approval": every step the person can approve right now, each with its own Approve. */
export function ChooseApprovalDialog(props: TProps) {
  const { steps, busyStepId, onClose, onApprove } = props;
  const { t } = useTranslation();
  const { formatDate } = useLocalizedDates();

  return (
    <Dialog
      open
      onOpenChange={(open) => {
        if (!open && !busyStepId) onClose();
      }}
    >
      <DialogContent size="md">
        <DialogMain>
          <DialogHeader>
            <DialogHeading>
              <DialogTitle>{t("approval.choose.title")}</DialogTitle>
            </DialogHeading>
          </DialogHeader>
          <DialogBody tabIndex={0}>
            {steps.length === 0 ? (
              <p className="text-13 text-secondary">{t("approval.choose.none")}</p>
            ) : (
              <ul className="space-y-2" data-testid="choose-approval-list">
                {steps.map((step) => (
                  <li
                    key={step.id}
                    className="flex items-center justify-between gap-3 rounded-md border border-subtle p-3"
                  >
                    <div className="min-w-0">
                      <p className="truncate text-body-sm-medium text-primary">{step.name}</p>
                      {step.due_date && (
                        <p className="text-12 text-tertiary">
                          {t("approval.due_on", { date: formatDate(step.due_date) })}
                        </p>
                      )}
                    </div>
                    <Button
                      variant="primary"
                      size="sm"
                      stretch="auto"
                      label={t("approve")}
                      aria-label={t("approval.approve_step", { name: step.name })}
                      loading={busyStepId === step.id}
                      disabled={!!busyStepId}
                      onClick={() => onApprove(step.id)}
                    />
                  </li>
                ))}
              </ul>
            )}
          </DialogBody>
        </DialogMain>
        <DialogActions>
          <Button
            variant="secondary"
            size="md"
            stretch="auto"
            onClick={onClose}
            disabled={!!busyStepId}
            label={t("close")}
          />
        </DialogActions>
      </DialogContent>
    </Dialog>
  );
}
