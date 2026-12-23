/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
// plane imports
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
// local imports
import { Tip } from "./tip";

type TProps = {
  number: number;
  /** Resolves when the version was withdrawn; a rejection keeps the dialog open (the caller shows the reason). */
  onWithdraw: (number: number) => Promise<void>;
};

/** "Withdraw" on the latest version, with a confirmation: the version stays in the history as withdrawn (C8b). */
export function WithdrawVersionControl(props: TProps) {
  const { number, onWithdraw } = props;
  const { t } = useTranslation();
  const [isOpen, setIsOpen] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const confirm = async () => {
    setIsSubmitting(true);
    try {
      await onWithdraw(number);
      setIsOpen(false);
    } catch {
      // the caller has said what went wrong
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <>
      <Tip label={t("approval.tooltips.withdraw")}>
        <Button
          variant="tertiary"
          size="sm"
          stretch="auto"
          label={t("approval.withdraw.action")}
          onClick={() => setIsOpen(true)}
          data-testid="acceptance-withdraw"
        />
      </Tip>
      {isOpen && (
        <Dialog
          open
          onOpenChange={(open) => {
            if (!open && !isSubmitting) setIsOpen(false);
          }}
        >
          <DialogContent size="md">
            <DialogMain>
              <DialogHeader>
                <DialogHeading>
                  <DialogTitle>{t("approval.withdraw.title", { number })}</DialogTitle>
                </DialogHeading>
              </DialogHeader>
              <DialogBody tabIndex={0}>
                <p className="text-13 text-secondary">{t("approval.withdraw.description")}</p>
              </DialogBody>
            </DialogMain>
            <DialogActions>
              <Button
                variant="secondary"
                size="md"
                stretch="auto"
                onClick={() => setIsOpen(false)}
                disabled={isSubmitting}
                label={t("cancel")}
              />
              <Button
                variant="danger"
                size="md"
                stretch="auto"
                loading={isSubmitting}
                onClick={() => void confirm()}
                label={t("approval.withdraw.confirm")}
                data-testid="acceptance-withdraw-confirm"
              />
            </DialogActions>
          </DialogContent>
        </Dialog>
      )}
    </>
  );
}
