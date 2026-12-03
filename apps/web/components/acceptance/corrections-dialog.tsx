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

/** Mirrors `MAX_COMMENT_LENGTH` of `plane/utils/approval/service.py`. */
export const MAX_CORRECTION_COMMENT_LENGTH = 2000;

type TProps = {
  version: number;
  /**
   * How many remarks on the version are still open. Decision 2 of the roadmap: with at least one, the comment is
   * optional; without, it is required.
   */
  openRemarks: number;
  onClose: () => void;
  /** Resolves when corrections were requested; a rejection keeps the dialog open. */
  onSubmit: (comment: string) => Promise<void>;
};

/** Asks what has to be corrected before a new version is added. Render it only while it is open. */
export function CorrectionsDialog(props: TProps) {
  const { version, openRemarks, onClose, onSubmit } = props;
  const { t } = useTranslation();
  const [comment, setComment] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);

  const trimmed = comment.trim();
  const isValid = (trimmed.length > 0 || openRemarks > 0) && trimmed.length <= MAX_CORRECTION_COMMENT_LENGTH;

  const handleSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!isValid || isSubmitting) return;
    setIsSubmitting(true);
    try {
      await onSubmit(trimmed);
      onClose();
    } catch {
      // the caller has said what went wrong; the comment stays to be sent again
      setIsSubmitting(false);
    }
  };

  return (
    <Dialog
      open
      onOpenChange={(open) => {
        if (!open && !isSubmitting) onClose();
      }}
    >
      <DialogContent size="md">
        <form onSubmit={handleSubmit} className="flex min-h-0 flex-1 flex-col">
          <DialogMain>
            <DialogHeader>
              <DialogHeading>
                <DialogTitle>{t("approval.corrections.title", { number: version })}</DialogTitle>
              </DialogHeading>
            </DialogHeader>
            <DialogBody tabIndex={0}>
              <div className="space-y-3">
                <p className="text-13 text-secondary">{t("approval.corrections.description")}</p>
                <div>
                  <label htmlFor="acceptance-corrections" className="mb-2 block text-14 font-medium text-secondary">
                    {t("approval.corrections.label")}
                  </label>
                  <TextAreaGroup resize="vertical">
                    <TextArea
                      id="acceptance-corrections"
                      size="md"
                      surface="field"
                      rows={4}
                      required={openRemarks === 0}
                      maxLength={MAX_CORRECTION_COMMENT_LENGTH}
                      value={comment}
                      placeholder={t("approval.corrections.placeholder")}
                      onChange={(event) => setComment(event.target.value)}
                      data-testid="acceptance-corrections-input"
                    />
                  </TextAreaGroup>
                  {openRemarks > 0 ? (
                    <p className="mt-2 text-12 text-tertiary">
                      {t("approval.corrections.open_remarks", { count: openRemarks })}
                    </p>
                  ) : (
                    <p className="mt-2 text-12 text-tertiary">{t("approval.corrections.comment_required")}</p>
                  )}
                </div>
              </div>
            </DialogBody>
          </DialogMain>
          <DialogActions>
            <Button
              variant="secondary"
              size="md"
              stretch="auto"
              onClick={onClose}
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
              label={t("approval.corrections.submit")}
            />
          </DialogActions>
        </form>
      </DialogContent>
    </Dialog>
  );
}
