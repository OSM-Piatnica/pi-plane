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
import type { TApprovalAnswerPayload, TApprovalCorrectionItem, TApprovalCorrectionRequest } from "@plane/types";
import { MAX_ANSWER_LENGTH, getItemKey } from "@plane/utils";
import type { TAnswerDraft } from "@plane/utils";
// local imports
import { useAnswerDrafts } from "./use-answer-drafts";

type TRowProps = {
  item: TApprovalCorrectionItem;
  draft: TAnswerDraft;
  onOutcome: (outcome: "fixed" | "explained") => void;
  onText: (text: string) => void;
};

function AnswerRow(props: TRowProps) {
  const { item, draft, onOutcome, onText } = props;
  const { t } = useTranslation();
  const label =
    item.kind === "remark" ? t("approval.reasons.remark", { page: item.page ?? 1 }) : t("approval.reasons.reason");
  return (
    <li className="space-y-2 rounded-md border border-subtle p-2" data-testid="acceptance-answer-row">
      <p className="text-12 text-tertiary">{label}</p>
      <p className="text-body-xs-regular whitespace-pre-wrap text-primary">{item.body}</p>
      <div className="flex gap-2">
        {(["fixed", "explained"] as const).map((outcome) => (
          <Button
            key={outcome}
            variant={draft.outcome === outcome ? "secondary" : "tertiary"}
            size="sm"
            stretch="auto"
            aria-pressed={draft.outcome === outcome}
            label={t(`approval.reasons.${outcome}`)}
            onClick={() => onOutcome(outcome)}
          />
        ))}
      </div>
      {draft.outcome && (
        <TextAreaGroup resize="vertical">
          <TextArea
            size="md"
            surface="field"
            rows={2}
            maxLength={MAX_ANSWER_LENGTH}
            value={draft.text}
            placeholder={t("approval.reasons.text_placeholder")}
            aria-label={t("approval.reasons.text_placeholder")}
            onChange={(event) => onText(event.target.value)}
          />
        </TextAreaGroup>
      )}
    </li>
  );
}

type TProps = {
  request: TApprovalCorrectionRequest;
  onClose: () => void;
  /** Resolves when the answers were sent; a rejection keeps the dialog open. */
  onSubmit: (answers: TApprovalAnswerPayload[]) => Promise<void>;
};

/** The owner answers each item of the request for corrections: fixed, or explained (C8b). Render only while open. */
export function AnswerCorrectionsDialog(props: TProps) {
  const { request, onClose, onSubmit } = props;
  const { t } = useTranslation();
  const { drafts, setOutcome, setText, isReady, toPayload } = useAnswerDrafts(request);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const handleSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!isReady || isSubmitting) return;
    setIsSubmitting(true);
    try {
      await onSubmit(toPayload());
      onClose();
    } catch {
      // the caller has said what went wrong; the answers stay to be sent again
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
                <DialogTitle>{t("approval.reasons.dialog_title")}</DialogTitle>
              </DialogHeading>
            </DialogHeader>
            <DialogBody tabIndex={0}>
              <div className="space-y-3">
                <p className="text-13 text-secondary">{t("approval.reasons.dialog_description")}</p>
                <ul className="space-y-2">
                  {request.items.map((item) => {
                    const key = getItemKey(item);
                    const draft = drafts.find((entry) => entry.key === key);
                    if (!draft) return null;
                    return (
                      <AnswerRow
                        key={key}
                        item={item}
                        draft={draft}
                        onOutcome={(outcome) => setOutcome(key, outcome)}
                        onText={(text) => setText(key, text)}
                      />
                    );
                  })}
                </ul>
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
              variant="primary"
              size="md"
              stretch="auto"
              type="submit"
              loading={isSubmitting}
              disabled={!isReady}
              label={t("approval.reasons.save")}
              data-testid="acceptance-answer-submit"
            />
          </DialogActions>
        </form>
      </DialogContent>
    </Dialog>
  );
}
