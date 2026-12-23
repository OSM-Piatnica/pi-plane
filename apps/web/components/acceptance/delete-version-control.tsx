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
import { TextArea, TextAreaGroup } from "@makeplane/propel/components/text-area";
import { useTranslation } from "@plane/i18n";
// local imports
import { Tip } from "./tip";

/** Mirrors `MAX_REASON_LENGTH` of `plane/utils/approval/removal.py`. */
export const MAX_REMOVAL_REASON_LENGTH = 1000;

type TProps = {
  number: number;
  /** Somebody has decided on the version: the reason is required, and the history keeps the decisions. */
  needsReason: boolean;
  /** Resolves when the file was removed; a rejection keeps the dialog open (the caller shows the reason). */
  onDelete: (number: number, reason: string) => Promise<void>;
};

/**
 * "Delete file" on a version, with a confirmation and the reason (C8d). Unlike withdrawing, this removes the file for
 * good; only a marker stays in the history. Meant for a file that must not be kept.
 */
export function DeleteVersionControl(props: TProps) {
  const { number, needsReason, onDelete } = props;
  const { t } = useTranslation();
  const [isOpen, setIsOpen] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [reason, setReason] = useState("");

  const trimmed = reason.trim();
  const isValid = (!needsReason || trimmed.length > 0) && trimmed.length <= MAX_REMOVAL_REASON_LENGTH;

  const close = () => {
    setIsOpen(false);
    setReason("");
  };

  const confirm = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!isValid || isSubmitting) return;
    setIsSubmitting(true);
    try {
      await onDelete(number, trimmed);
      close();
    } catch {
      // the caller has said what went wrong; the reason stays to be sent again
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <>
      <Tip label={t("approval.tooltips.delete_file")}>
        <Button
          variant="tertiary"
          size="sm"
          stretch="auto"
          label={t("approval.delete.action")}
          onClick={() => setIsOpen(true)}
          data-testid="acceptance-delete-file"
        />
      </Tip>
      {isOpen && (
        <Dialog
          open
          onOpenChange={(open) => {
            if (!open && !isSubmitting) close();
          }}
        >
          <DialogContent size="md">
            <form onSubmit={(event) => void confirm(event)} className="flex min-h-0 flex-1 flex-col">
              <DialogMain>
                <DialogHeader>
                  <DialogHeading>
                    <DialogTitle>{t("approval.delete.title", { number })}</DialogTitle>
                  </DialogHeading>
                </DialogHeader>
                <DialogBody tabIndex={0}>
                  <div className="space-y-3">
                    <p className="text-13 text-secondary">
                      {t(needsReason ? "approval.delete.description_decided" : "approval.delete.description")}
                    </p>
                    <div>
                      <label
                        htmlFor="acceptance-delete-reason"
                        className="mb-2 block text-14 font-medium text-secondary"
                      >
                        {t(needsReason ? "approval.delete.reason_label_required" : "approval.delete.reason_label")}
                      </label>
                      <TextAreaGroup resize="vertical">
                        <TextArea
                          id="acceptance-delete-reason"
                          size="md"
                          surface="field"
                          rows={3}
                          required={needsReason}
                          maxLength={MAX_REMOVAL_REASON_LENGTH}
                          value={reason}
                          placeholder={t("approval.delete.reason_placeholder")}
                          onChange={(event) => setReason(event.target.value)}
                          data-testid="acceptance-delete-reason"
                        />
                      </TextAreaGroup>
                      <p className="mt-2 text-12 text-tertiary">{t("approval.delete.reason_hint")}</p>
                    </div>
                  </div>
                </DialogBody>
              </DialogMain>
              <DialogActions>
                <Button
                  variant="secondary"
                  size="md"
                  stretch="auto"
                  onClick={close}
                  disabled={isSubmitting}
                  label={t("cancel")}
                />
                <Button
                  variant="danger"
                  size="md"
                  stretch="auto"
                  type="submit"
                  loading={isSubmitting}
                  disabled={!isValid}
                  label={t("approval.delete.confirm")}
                  data-testid="acceptance-delete-file-confirm"
                />
              </DialogActions>
            </form>
          </DialogContent>
        </Dialog>
      )}
    </>
  );
}
