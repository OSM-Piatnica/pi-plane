/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useEffect, useRef } from "react";
import { Button } from "@makeplane/propel/components/button";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { LITE_CORRECTION_COMMENT_MAX, validateLiteCorrectionComment } from "@/helpers/lite-detail";
import { LITE_TOUCH_BUTTONS_CLASS, LITE_TOUCH_FIELD_CLASS } from "@/helpers/lite-mobile";

type Props = {
  comment: string;
  onChange: (comment: string) => void;
  isBusy: boolean;
  /** Called with a comment that passed the check */
  onSubmit: () => void;
  onCancel: () => void;
};

/** The form of a request for corrections: a required comment, sent only when it is valid */
export function LiteCorrectionsForm(props: Props) {
  const { comment, onChange, isBusy, onSubmit, onCancel } = props;
  const { t } = useTranslation();
  const commentProblem = validateLiteCorrectionComment(comment);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  // the form opens where the person tapped "Request corrections", which on a phone may be a screen away from the
  // sticky bar: bring the field into view, above the on-screen keyboard
  useEffect(() => {
    textareaRef.current?.focus();
    textareaRef.current?.scrollIntoView({ block: "center" });
  }, []);

  return (
    <form
      className="space-y-2"
      onSubmit={(event) => {
        event.preventDefault();
        if (commentProblem) return;
        onSubmit();
      }}
    >
      <label htmlFor="lite-detail-corrections" className="text-12 text-secondary">
        {t("lite.detail.review.comment_label")}
      </label>
      <textarea
        id="lite-detail-corrections"
        ref={textareaRef}
        value={comment}
        onChange={(event) => onChange(event.target.value)}
        rows={3}
        maxLength={LITE_CORRECTION_COMMENT_MAX}
        className={cn(
          "w-full scroll-my-24 rounded-md border border-subtle bg-surface-1 p-2 text-13 text-primary",
          LITE_TOUCH_FIELD_CLASS
        )}
      />
      <div
        className={cn(
          "flex flex-wrap items-center gap-2 max-md:flex-col-reverse max-md:items-stretch",
          LITE_TOUCH_BUTTONS_CLASS
        )}
      >
        <Button
          type="submit"
          variant="primary"
          stretch="auto"
          size="sm"
          disabled={isBusy || !!commentProblem}
          label={t("lite.detail.review.request_corrections")}
        />
        <Button
          type="button"
          variant="secondary"
          stretch="auto"
          size="sm"
          disabled={isBusy}
          onClick={onCancel}
          label={t("common.cancel")}
        />
      </div>
    </form>
  );
}
