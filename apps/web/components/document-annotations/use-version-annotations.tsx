/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import type { ReactNode } from "react";
import { observer } from "mobx-react";
import useSWR from "swr";
import { useTranslation } from "@plane/i18n";
import type { TDocumentAnnotation, TDocumentVersionRef } from "@plane/types";
import { setToast } from "@plane/blocks/toast";
import { getPreviewKind } from "@/components/document-viewer";
import type { TDocumentSource, TRenderedPage } from "@/components/document-viewer";
import { useDocumentAnnotation } from "@/hooks/store/use-document-annotation";
import { useUser } from "@/hooks/store/user";
import { AnnotationOverlay } from "./annotation-overlay";
import { AnnotationPanel } from "./annotation-panel";
import { exportAnnotations } from "./export";
import type { TAnnotationExportFormat } from "./export";
import { draftToCreate, exportFileName, remarksOnPage, toExportNotes, versionKey } from "./helpers";
import type { TAnnotationDraft, TAnnotationTool } from "./types";

/** A version of a document as the viewer shows it: the file, and where its remarks live. */
export type TAnnotatedVersion = { source: TDocumentSource; version: TDocumentVersionRef };

export const isPdfSource = (source: TDocumentSource) => getPreviewKind(source.mimeType, source.name) === "pdf";

/** Read-only markers of a version shown in a compare panel. */
export const CompareMarkers = observer(function CompareMarkers(props: {
  version: TDocumentVersionRef;
  page: TRenderedPage;
}) {
  const { version, page } = props;
  const { getAnnotations, fetchAnnotations } = useDocumentAnnotation();
  useSWR(`DOCUMENT_ANNOTATIONS_${versionKey(version)}`, () => fetchAnnotations(version), {
    revalidateOnFocus: false,
  });
  return (
    <AnnotationOverlay page={page} remarks={remarksOnPage(getAnnotations(version) ?? [], page.page)} tool="view" />
  );
});

type TRenderers = {
  annotatable: boolean;
  renderOverlay: (page: TRenderedPage) => ReactNode;
  renderFooter: (state: { page: number }) => ReactNode;
  /** Puts the tool and the remark being written back to Browse; call it when the viewer closes. */
  reset: () => void;
};

/**
 * What a viewer of one version of a document needs for its remarks (roadmap step C3): the overlay with the markers,
 * the panel under the page with the tools, and their state. The modal and the inline pane share it. Older versions are
 * read-only. Remarks are offered on PDFs only.
 */
export const useVersionAnnotations = (
  version: TDocumentVersionRef,
  source: TDocumentSource,
  isActive: boolean
): TRenderers => {
  const { t } = useTranslation();
  const store = useDocumentAnnotation();
  const { data: currentUser } = useUser();
  const [tool, setTool] = useState<TAnnotationTool>("view");
  const [draft, setDraft] = useState<TAnnotationDraft | undefined>(undefined);
  const [selectedId, setSelectedId] = useState<string | undefined>(undefined);
  const [exporting, setExporting] = useState<TAnnotationExportFormat | undefined>(undefined);
  const annotatable = isPdfSource(source);
  const readOnly = !version.isLatest;

  useSWR(
    isActive && annotatable ? `DOCUMENT_ANNOTATIONS_${versionKey(version)}` : null,
    () => store.fetchAnnotations(version),
    { revalidateOnFocus: false }
  );
  const annotations = store.getAnnotations(version);

  const fail = () =>
    setToast({ type: "error", title: t("toast.error"), message: t("document_annotations.save_error") });

  const changeTool = (next: TAnnotationTool) => {
    setDraft(undefined);
    setTool(next);
  };

  const startDraft = (next: TAnnotationDraft | undefined) => {
    setDraft(next);
    setTool("view");
  };

  const select = (annotation: TDocumentAnnotation) => {
    setSelectedId(annotation.id);
    setDraft(undefined);
  };

  const save = async (value: TAnnotationDraft, body: string) => {
    if (value.mode === "edit") {
      await store.editAnnotation(version, value.annotationId, body);
    } else {
      const created = await store.addAnnotation(version, draftToCreate(value, body));
      setSelectedId(created.id);
    }
    setDraft(undefined);
  };

  const exportAs = async (format: TAnnotationExportFormat) => {
    setExporting(format);
    try {
      const suffix = `-v${version.number}-${t("document_annotations.file_suffix")}`;
      const name = exportFileName(source.name, suffix, format === "pdf" ? "pdf" : "xfdf");
      await exportAnnotations(source, toExportNotes(annotations ?? []), format, name);
    } catch {
      setToast({ type: "error", title: t("toast.error"), message: t("document_annotations.export_error") });
    } finally {
      setExporting(undefined);
    }
  };

  return {
    annotatable,
    reset: () => {
      setDraft(undefined);
      setTool("view");
    },
    renderOverlay: (page) => (
      <AnnotationOverlay
        page={page}
        remarks={remarksOnPage(annotations ?? [], page.page)}
        tool={readOnly ? "view" : tool}
        draft={draft}
        selectedId={selectedId}
        onSelect={select}
        onDraw={readOnly ? undefined : startDraft}
      />
    ),
    renderFooter: ({ page }) => (
      <AnnotationPanel
        page={page}
        annotations={annotations}
        tool={tool}
        draft={draft}
        selectedId={selectedId}
        readOnly={readOnly}
        exporting={exporting}
        currentUserId={currentUser?.id}
        onToolChange={changeTool}
        onDraft={startDraft}
        onSelect={select}
        onSave={save}
        onReply={async (parentId, body) => {
          await store.reply(version, parentId, body);
        }}
        onToggleResolved={(annotation) => {
          store.setResolved(version, annotation.id, annotation.resolved_at === null).catch(fail);
        }}
        onRemove={(annotation) => {
          store.removeAnnotation(version, annotation.id).catch(fail);
        }}
        onExport={(format) => void exportAs(format)}
      />
    ),
  };
};
