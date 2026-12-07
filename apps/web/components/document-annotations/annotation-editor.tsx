/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import type { FormEvent } from "react";
import { useTranslation } from "@plane/i18n";
import { Button } from "@makeplane/propel/components/button";
import { TextArea } from "@makeplane/propel/components/text-area";

/** The Studio prototype's limit on the text of a remark, also enforced by the API. */
export const MAX_REMARK_LENGTH = 2000;

type TAnnotationEditorProps = {
  heading: string;
  initialBody?: string;
  placeholder: string;
  submitLabel: string;
  onSubmit: (body: string) => Promise<void>;
  onCancel: () => void;
};

/** A small form for the text of a remark or a reply. Keeps the text when saving fails. */
export function AnnotationEditor(props: TAnnotationEditorProps) {
  const { heading, initialBody = "", placeholder, submitLabel, onSubmit, onCancel } = props;
  const { t } = useTranslation();
  const [body, setBody] = useState(initialBody);
  const [saving, setSaving] = useState(false);
  const [failed, setFailed] = useState(false);

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const text = body.trim();
    if (!text || saving) return;
    setSaving(true);
    setFailed(false);
    try {
      await onSubmit(text);
    } catch {
      setFailed(true);
    } finally {
      setSaving(false);
    }
  };

  return (
    <form className="flex flex-col gap-2" onSubmit={(event) => void submit(event)}>
      <p className="text-12 font-medium text-primary">{heading}</p>
      <TextArea
        size="md"
        surface="field"
        aria-label={heading}
        value={body}
        placeholder={placeholder}
        maxLength={MAX_REMARK_LENGTH}
        autoResize
        maxRows={6}
        // oxlint-disable-next-line jsx-a11y/no-autofocus -- the form opens because the person just asked to write
        autoFocus
        onChange={(event) => setBody(event.target.value)}
      />
      {failed && (
        <p role="alert" className="text-12 text-danger-primary">
          {t("document_annotations.save_error")}
        </p>
      )}
      <div className="flex gap-2">
        <Button
          type="submit"
          variant="primary"
          size="sm"
          stretch="auto"
          label={submitLabel}
          loading={saving}
          disabled={!body.trim()}
        />
        <Button
          variant="secondary"
          size="sm"
          stretch="auto"
          label={t("document_annotations.cancel")}
          onClick={onCancel}
        />
      </div>
    </form>
  );
}
