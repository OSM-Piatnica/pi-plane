/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import { observer } from "mobx-react";
import useSWR from "swr";
import { useTranslation } from "@plane/i18n";
import type { TDocumentAnnotation, TDocumentVersionRef } from "@plane/types";
import { setToast } from "@plane/blocks/toast";
import { DocumentViewerModal, getPreviewKind } from "@/components/document-viewer";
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

type TDocumentVersionViewerProps = {
  isOpen: boolean;
  onClose: () => void;
  current: TAnnotatedVersion;
  /** Other versions to compare with; their remarks are shown read-only. */
  compareWith?: TAnnotatedVersion[];
};

const isPdf = (source: TDocumentSource) => getPreviewKind(source.mimeType, source.name) === "pdf";

/** Read-only markers of a version shown in a compare panel. */
const CompareMarkers = observer(function CompareMarkers(props: { version: TDocumentVersionRef; page: TRenderedPage }) {
  const { version, page } = props;
  const { getAnnotations, fetchAnnotations } = useDocumentAnnotation();
  useSWR(`DOCUMENT_ANNOTATIONS_${versionKey(version)}`, () => fetchAnnotations(version), {
    revalidateOnFocus: false,
  });
  return (
    <AnnotationOverlay page={page} remarks={remarksOnPage(getAnnotations(version) ?? [], page.page)} tool="view" />
  );
});

/**
 * The document viewer for one version of a document from the document store, with its remarks (roadmap step C3):
 * Browse plus three tools (page comment, comment at a point, mark an area), the remarks of the current page under the
 * preview, resolve and reopen, replies, and the XFDF and "PDF with comments" exports. Older versions and compare
 * panels are read-only. Remarks are offered on PDFs only, as in the Studio prototype; other files open in the plain
 * viewer.
 */
export const DocumentVersionViewer = observer(function DocumentVersionViewer(props: TDocumentVersionViewerProps) {
  const { isOpen, onClose, current, compareWith = [] } = props;
  const { source, version } = current;
  const { t } = useTranslation();
  const store = useDocumentAnnotation();
  const { data: currentUser } = useUser();
  const [tool, setTool] = useState<TAnnotationTool>("view");
  const [draft, setDraft] = useState<TAnnotationDraft | undefined>(undefined);
  const [selectedId, setSelectedId] = useState<string | undefined>(undefined);
  const [exporting, setExporting] = useState<TAnnotationExportFormat | undefined>(undefined);
  const annotatable = isPdf(source);
  const readOnly = !version.isLatest;

  useSWR(
    isOpen && annotatable ? `DOCUMENT_ANNOTATIONS_${versionKey(version)}` : null,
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

  const compareCandidates = compareWith.map((item) => item.source);
  const compareVersions = new Map(compareWith.map((item) => [item.source.id, item.version]));

  if (!annotatable)
    return (
      <DocumentViewerModal isOpen={isOpen} onClose={onClose} source={source} compareCandidates={compareCandidates} />
    );

  return (
    <DocumentViewerModal
      isOpen={isOpen}
      onClose={() => {
        setDraft(undefined);
        setTool("view");
        onClose();
      }}
      source={source}
      compareCandidates={compareCandidates}
      renderOverlay={(page) => (
        <AnnotationOverlay
          page={page}
          remarks={remarksOnPage(annotations ?? [], page.page)}
          tool={readOnly ? "view" : tool}
          draft={draft}
          selectedId={selectedId}
          onSelect={select}
          onDraw={readOnly ? undefined : startDraft}
        />
      )}
      renderCompareOverlay={(other, page) => {
        const otherVersion = compareVersions.get(other.id);
        return otherVersion && isPdf(other) ? <CompareMarkers version={otherVersion} page={page} /> : null;
      }}
      renderFooter={({ page }) => (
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
      )}
    />
  );
});
