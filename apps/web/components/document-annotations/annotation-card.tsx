/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import { useTranslation } from "@plane/i18n";
import type { TDocumentAnnotation } from "@plane/types";
import { cn } from "@plane/utils";
import { TextButton } from "@makeplane/propel/components/text-button";
import { useLocalizedDates } from "@/hooks/use-localized-dates";
import { AnnotationEditor } from "./annotation-editor";
import { isResolved } from "./helpers";

type TAnnotationCardProps = {
  remark: TDocumentAnnotation;
  replies: TDocumentAnnotation[];
  selected: boolean;
  currentUserId: string | undefined;
  readOnly: boolean;
  onSelect: () => void;
  onEdit: () => void;
  onToggleResolved: () => void;
  onRemove: (annotation: TDocumentAnnotation) => void;
  onReply: (body: string) => Promise<void>;
};

/** One remark with its replies and the actions the person may take on it. */
export function AnnotationCard(props: TAnnotationCardProps) {
  const { remark, replies, selected, currentUserId, readOnly, onSelect, onEdit, onToggleResolved, onRemove, onReply } =
    props;
  const { t } = useTranslation();
  const { formatDate, formatTime } = useLocalizedDates();
  const when = (value: string) => `${formatDate(value)} ${formatTime(value)}`;
  const [replying, setReplying] = useState(false);
  const resolved = isResolved(remark);
  const own = (annotation: TDocumentAnnotation) => annotation.author !== null && annotation.author === currentUserId;
  const kindKey = remark.kind === "rect" ? "kind_rect" : remark.kind === "pin" ? "kind_pin" : "kind_page";

  return (
    <li
      className={cn(
        "rounded-md border p-3",
        selected ? "border-accent-strong" : "border-subtle",
        resolved && "bg-layer-1"
      )}
    >
      <button type="button" className="block w-full text-left" onClick={onSelect}>
        <span className="flex flex-wrap items-baseline gap-x-2 text-12">
          <span className="font-medium text-primary">{remark.author_name}</span>
          <span className="text-tertiary">
            {when(remark.created_at)} · {t(`document_annotations.${kindKey}`)}
            {remark.edited_at && ` · ${t("document_annotations.edited")}`}
          </span>
          {resolved && <span className="text-success-primary">{t("document_annotations.resolved")}</span>}
        </span>
        <span className={cn("mt-1 block text-13 whitespace-pre-wrap", resolved ? "text-tertiary" : "text-primary")}>
          {remark.body}
        </span>
      </button>

      {replies.length > 0 && (
        <ul className="mt-2 flex flex-col gap-2 border-l-2 border-subtle pl-3">
          {replies.map((reply) => (
            <li key={reply.id} className="text-12">
              <span className="font-medium text-primary">{reply.author_name}</span>{" "}
              <span className="text-tertiary">{when(reply.created_at)}</span>
              <span className="block text-13 whitespace-pre-wrap text-primary">{reply.body}</span>
              {!readOnly && own(reply) && (
                <TextButton
                  variant="secondary"
                  size="md"
                  label={t("document_annotations.delete")}
                  onClick={() => onRemove(reply)}
                />
              )}
            </li>
          ))}
        </ul>
      )}

      {!readOnly && !replying && (
        <div className="mt-2 flex flex-wrap gap-3">
          <TextButton
            variant="secondary"
            size="md"
            label={t("document_annotations.reply")}
            onClick={() => setReplying(true)}
          />
          <TextButton
            variant="secondary"
            size="md"
            label={resolved ? t("document_annotations.reopen") : t("document_annotations.resolve")}
            onClick={onToggleResolved}
          />
          {own(remark) && (
            <>
              <TextButton variant="secondary" size="md" label={t("document_annotations.edit")} onClick={onEdit} />
              <TextButton
                variant="secondary"
                size="md"
                label={t("document_annotations.delete")}
                onClick={() => onRemove(remark)}
              />
            </>
          )}
        </div>
      )}

      {replying && (
        <div className="mt-2">
          <AnnotationEditor
            heading={t("document_annotations.reply")}
            placeholder={t("document_annotations.reply_placeholder")}
            submitLabel={t("document_annotations.send_reply")}
            onSubmit={async (body) => {
              await onReply(body);
              setReplying(false);
            }}
            onCancel={() => setReplying(false)}
          />
        </div>
      )}
    </li>
  );
}
