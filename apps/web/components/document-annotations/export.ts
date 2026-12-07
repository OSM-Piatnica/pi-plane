/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { annotatedPDF, downloadExport, serializeXFDF } from "@plane/utils";
import type { TAnnotationNote } from "@plane/utils";
import { destroyPdf, openPdf } from "@/components/document-viewer/pdfjs";
import type { TDocumentSource } from "@/components/document-viewer/types";
import { fetchSourceBytes } from "@/components/document-viewer/use-loaded-document";

export type TAnnotationExportFormat = "xfdf" | "pdf";

/**
 * Builds and downloads an export of the remarks: the XFDF file, or a new copy of the PDF with the remarks as standard
 * annotations. Both start from the original bytes of the version, fetched again, so the original is never changed and
 * repeating an export never doubles the remarks. pdf-lib is loaded only here, on the first "PDF with comments".
 */
export async function exportAnnotations(
  source: TDocumentSource,
  notes: TAnnotationNote[],
  format: TAnnotationExportFormat,
  fileName: string
): Promise<void> {
  const bytes = await fetchSourceBytes(source, new AbortController().signal);
  // pdf.js may hand its copy of the bytes to its worker, so it gets a copy of its own
  const pdf = await openPdf(bytes.slice(0));
  try {
    const xfdf = await serializeXFDF(notes, { name: source.name }, pdf);
    if (format === "xfdf") {
      downloadExport(new Blob([xfdf], { type: "application/vnd.adobe.xfdf;charset=utf-8" }), fileName);
      return;
    }
    const annotated = await annotatedPDF(bytes, xfdf);
    downloadExport(new Blob([annotated as BlobPart], { type: "application/pdf" }), fileName);
  } finally {
    destroyPdf(pdf);
  }
}
