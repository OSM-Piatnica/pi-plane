/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

// Port of `annotatedPDF` and `downloadExport` from `dist/annotation-export.js` of the Studio
// opakowań v5 prototype (roadmap step C3).

import type { PDFArray as TPDFArray, PDFDict, PDFPage, PDFRef } from "pdf-lib";
import { AnnotationExportError } from "./types";
import type { TParsedAnnotationNote, TXmlParserConstructor } from "./types";
import { PAGE_SUBJECT, PIN_SUBJECT, RECT_SUBJECT, parseXFDF, pdfDate } from "./xfdf";

/** pdf-lib is large; it is loaded the first time a "PDF with comments" is built, never up front. */
const loadPdfLib = () => import("pdf-lib");

/**
 * A new copy of the PDF with the XFDF notes embedded as standard annotations: comments as `Text`,
 * areas as `Square`, each with an appearance stream (not flattened into the page content). A
 * resolved note gets a Review / Completed reply. Annotations already in the PDF are kept.
 *
 * Always starts from a copy of the original bytes, which are never changed, so exporting twice
 * never doubles the notes.
 */
export async function annotatedPDF(
  sourceBytes: ArrayBuffer | Uint8Array,
  xfdf: string,
  Parser?: TXmlParserConstructor
): Promise<Uint8Array> {
  const { PDFDocument, PDFName, PDFHexString, PDFString, PDFArray } = await loadPdfLib();
  // Always load a new document from a COPY of the original bytes. Never assign it back to the source.
  const doc = await PDFDocument.load(new Uint8Array(sourceBytes).slice(), { updateMetadata: false });
  const context = doc.context;
  const pages = doc.getPages();
  const notes = parseXFDF(xfdf, Parser);

  function appearance(note: TParsedAnnotationNote): PDFRef {
    const rect = note.pdfRect ?? [0, 0, 0, 0];
    const width = rect[2] - rect[0];
    const height = rect[3] - rect[1];
    let ops: string;
    let resources = {};
    if (note.kind === "rect") {
      resources = { ExtGState: { GS: { Type: "ExtGState", ca: 0.25, CA: 1 } } };
      ops = `q /GS gs 1 .883 .235 rg .882 .659 .129 RG 2 w 1 1 ${Math.max(0.1, width - 2)} ${Math.max(0.1, height - 2)} re B Q`;
    } else {
      ops = `q .812 .376 .235 rg 0 0 ${width} ${height} re f 1 1 1 RG 1.4 w ${width * 0.2} ${height * 0.7} m ${width * 0.8} ${height * 0.7} l S ${width * 0.2} ${height * 0.5} m ${width * 0.8} ${height * 0.5} l S ${width * 0.2} ${height * 0.3} m ${width * 0.6} ${height * 0.3} l S Q`;
    }
    return context.register(
      context.flateStream(ops, {
        Type: "XObject",
        Subtype: "Form",
        FormType: 1,
        BBox: [0, 0, width, height],
        Matrix: [1, 0, 0, 1, 0, 0],
        Resources: resources,
      })
    );
  }

  function add(page: PDFPage, dict: PDFDict): PDFRef {
    const ref = context.register(dict);
    let annots = page.node.lookupMaybe(PDFName.of("Annots"), PDFArray) as TPDFArray | undefined;
    if (!annots) {
      annots = context.obj([]);
      page.node.set(PDFName.of("Annots"), annots);
    }
    annots.push(ref);
    return ref;
  }

  for (const note of notes) {
    const page = pages[note.page - 1];
    if (!page) throw new AnnotationExportError("page_out_of_range", "A remark points at a page the PDF does not have.");
    const rect = note.pdfRect ?? [0, 0, 0, 0];
    const dict = context.obj({
      Type: "Annot",
      Subtype: note.kind === "rect" ? "Square" : "Text",
      Rect: rect,
      P: page.ref,
      F: 4,
      NM: PDFHexString.fromText(note.id),
      T: PDFHexString.fromText(note.author),
      Contents: PDFHexString.fromText(note.comment.replace(/\r?\n/g, "\r")),
      Subj: PDFHexString.fromText(
        note.kind === "rect" ? RECT_SUBJECT : note.kind === "page" ? PAGE_SUBJECT : PIN_SUBJECT
      ),
      M: PDFString.of(pdfDate(note.updated)),
      CreationDate: PDFString.of(pdfDate(note.date)),
      C: note.kind === "rect" ? [0.882, 0.659, 0.129] : [0.812, 0.376, 0.235],
      AP: { N: appearance(note) },
    });
    if (note.kind === "rect") {
      dict.set(PDFName.of("IC"), context.obj([1, 0.883, 0.235]));
      dict.set(PDFName.of("BS"), context.obj({ Type: "Border", W: 2, S: "S" }));
    } else {
      dict.set(PDFName.of("Name"), PDFName.of("Comment"));
      dict.set(PDFName.of("Open"), context.obj(false));
    }
    const ref = add(page, dict);
    if (note.resolved)
      add(
        page,
        context.obj({
          Type: "Annot",
          Subtype: "Text",
          Rect: rect,
          P: page.ref,
          IRT: ref,
          RT: "R",
          State: PDFString.of("Completed"),
          StateModel: PDFString.of("Review"),
          NM: PDFHexString.fromText(note.id + "-review-state"),
          T: PDFHexString.fromText(note.author),
          Contents: PDFHexString.fromText("Completed"),
          M: PDFString.of(pdfDate(note.updated)),
          CreationDate: PDFString.of(pdfDate(note.updated)),
          Name: "Comment",
        })
      );
  }
  return doc.save({ useObjectStreams: false, updateFieldAppearances: false });
}

/** Hands a file to the browser as a download. */
export function downloadExport(blob: Blob, name: string): void {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
