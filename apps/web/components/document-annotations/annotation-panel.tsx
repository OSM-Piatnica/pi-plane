/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useTranslation } from "@plane/i18n";
import type { TDocumentAnnotation } from "@plane/types";
import { AnnotationCard } from "./annotation-card";
import { AnnotationEditor } from "./annotation-editor";
import { AnnotationToolbar } from "./annotation-toolbar";
import type { TAnnotationExportFormat } from "./export";
import { remarksOnPage, repliesByRemark } from "./helpers";
import type { TAnnotationDraft, TAnnotationTool } from "./types";

export type TAnnotationActions = {
  onToolChange: (tool: TAnnotationTool) => void;
  onDraft: (draft: TAnnotationDraft | undefined) => void;
  onSelect: (annotation: TDocumentAnnotation) => void;
  onSave: (draft: TAnnotationDraft, body: string) => Promise<void>;
  onReply: (parentId: string, body: string) => Promise<void>;
  onToggleResolved: (annotation: TDocumentAnnotation) => void;
  onRemove: (annotation: TDocumentAnnotation) => void;
  onExport: (format: TAnnotationExportFormat) => void;
};

type TAnnotationPanelProps = TAnnotationActions & {
  page: number;
  annotations: TDocumentAnnotation[] | undefined;
  tool: TAnnotationTool;
  draft: TAnnotationDraft | undefined;
  selectedId: string | undefined;
  readOnly: boolean;
  exporting: TAnnotationExportFormat | undefined;
  currentUserId: string | undefined;
};

const draftHeadingKey = (draft: TAnnotationDraft) =>
  draft.mode === "edit" ? "document_annotations.edit_remark" : "document_annotations.new_remark";

/** Under the page: the tools, the form of the remark being written, and the remarks of the current page. */
export function AnnotationPanel(props: TAnnotationPanelProps) {
  const { page, annotations, tool, draft, selectedId, readOnly, exporting, currentUserId } = props;
  const { t } = useTranslation();
  const remarks = remarksOnPage(annotations ?? [], page);
  const replies = repliesByRemark(annotations ?? []);
  const hint =
    tool === "pin" ? t("document_annotations.hint_pin") : tool === "rect" ? t("document_annotations.hint_rect") : "";

  return (
    <div className="flex max-h-[40%] min-h-0 flex-col gap-3 overflow-y-auto border-t border-subtle px-4 py-3">
      <AnnotationToolbar
        tool={tool}
        readOnly={readOnly}
        exporting={exporting}
        onToolChange={props.onToolChange}
        onPageComment={() => props.onDraft({ mode: "new", kind: "page", page })}
        onExport={props.onExport}
      />
      {readOnly && <p className="text-12 text-secondary">{t("document_annotations.read_only")}</p>}
      {hint && !draft && (
        <p role="status" className="text-12 text-secondary">
          {hint}
        </p>
      )}
      {draft && !readOnly && (
        <AnnotationEditor
          key={draft.mode === "edit" ? draft.annotationId : `${draft.kind}-${draft.page}`}
          heading={t(draftHeadingKey(draft), { page: draft.page })}
          initialBody={draft.mode === "edit" ? draft.body : ""}
          placeholder={t("document_annotations.body_placeholder")}
          submitLabel={t("document_annotations.save")}
          onSubmit={(body) => props.onSave(draft, body)}
          onCancel={() => props.onDraft(undefined)}
        />
      )}
      <section aria-label={t("document_annotations.list_heading", { page, count: remarks.length })}>
        <h3 className="mb-2 text-12 font-medium text-secondary">
          {t("document_annotations.list_heading", { page, count: remarks.length })}
        </h3>
        {remarks.length === 0 ? (
          <p className="text-12 text-tertiary">{t("document_annotations.empty")}</p>
        ) : (
          <ul className="flex flex-col gap-2">
            {remarks.map((remark) => (
              <AnnotationCard
                key={remark.id}
                remark={remark}
                replies={replies.get(remark.id) ?? []}
                selected={remark.id === selectedId}
                currentUserId={currentUserId}
                readOnly={readOnly}
                onSelect={() => props.onSelect(remark)}
                onEdit={() => props.onDraft({ mode: "edit", annotationId: remark.id, page, body: remark.body })}
                onToggleResolved={() => props.onToggleResolved(remark)}
                onRemove={props.onRemove}
                onReply={(body) => props.onReply(remark.id, body)}
              />
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
