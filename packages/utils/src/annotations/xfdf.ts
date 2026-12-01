/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

// Port of `dist/annotation-export.js` of the Studio opakowań v5 prototype (roadmap step C3). The
// function boundaries are kept so the two can be compared: pdfDate, isoDate, noteRect,
// serializeXFDF, parseXFDF, decodeXFDF. The output is the prototype's, byte for byte, including the
// Polish subjects: they mark page comments apart from pins when an XFDF file is read back.

import { AnnotationExportError } from "./types";
import type {
  TAnnotationNote,
  TParsedAnnotationNote,
  TPdfDocumentLike,
  TPdfViewportLike,
  TXmlParserConstructor,
} from "./types";

export const XFDF_NAMESPACE = "http://ns.adobe.com/xfdf/";
export const PAGE_SUBJECT = "Komentarz do strony";
export const PIN_SUBJECT = "Komentarz w punkcie";
export const RECT_SUBJECT = "Zaznaczony obszar";
/** Marker colours of the prototype: areas amber, comments terracotta. */
export const RECT_COLOR = "#E1A821";
export const COMMENT_COLOR = "#CF603C";

const XML_ENTITIES: Record<string, string> = {
  "&": "&amp;",
  "<": "&lt;",
  ">": "&gt;",
  '"': "&quot;",
  "'": "&apos;",
  "\r": "&#13;",
};

/** Escapes a value for an XML attribute or text, dropping the control characters XML 1.0 forbids. */
export const xml = (value: unknown): string =>
  String(value ?? "")
    // oxlint-disable-next-line no-control-regex -- removing exactly these characters is the point
    .replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F]/g, "")
    .replace(/[&<>"'\r]/g, (character) => XML_ENTITIES[character]);

/** A date in PDF form, `D:YYYYMMDDHHmmSSZ` (UTC); an invalid value gives the current time. */
export function pdfDate(value: string | number | Date | undefined): string {
  const date = new Date(value ?? Number.NaN);
  if (Number.isNaN(date.valueOf())) return pdfDate(new Date().toISOString());
  return "D:" + date.toISOString().slice(0, 19).replace(/[-:T]/g, "") + "Z";
}

/** The ISO 8601 form of a PDF date written by {@link pdfDate}; anything else gives the current time. */
export function isoDate(value: string | null | undefined): string {
  const match = /^D:(\d{4})(\d\d)(\d\d)(\d\d)(\d\d)(\d\d)Z$/.exec(value || "");
  return match ? `${match[1]}-${match[2]}-${match[3]}T${match[4]}:${match[5]}:${match[6]}Z` : new Date().toISOString();
}

/**
 * The note's rectangle `[x1, y1, x2, y2]` in PDF user space. An area maps its corners; a pin is a
 * 24 × 24 box (at scale 1) centred on the point; a page comment is that box at 24, 24 from the top
 * left corner. The viewport must be at scale 1.
 */
export function noteRect(note: TAnnotationNote, viewport: TPdfViewportLike): number[] {
  let a: [number, number];
  let b: [number, number];
  if (note.kind === "rect") {
    a = [(note.x ?? 0) * viewport.width, (note.y ?? 0) * viewport.height];
    b = [((note.x ?? 0) + (note.w ?? 0)) * viewport.width, ((note.y ?? 0) + (note.h ?? 0)) * viewport.height];
  } else {
    const x = note.kind === "page" ? 24 : (note.x ?? 0) * viewport.width;
    const y = note.kind === "page" ? 24 : (note.y ?? 0) * viewport.height;
    a = [x - 12, y - 12];
    b = [x + 12, y + 12];
  }
  const p = viewport.convertToPdfPoint(...a);
  const q = viewport.convertToPdfPoint(...b);
  return [Math.min(p[0], q[0]), Math.min(p[1], q[1]), Math.max(p[0], q[0]), Math.max(p[1], q[1])];
}

/** The scale-1 viewport of every page the notes use, each page asked for once. */
async function viewportsOf(pdf: TPdfDocumentLike, notes: { page: number }[]): Promise<Map<number, TPdfViewportLike>> {
  const pages = [...new Set(notes.map((note) => note.page))];
  const viewports = await Promise.all(pages.map(async (page) => (await pdf.getPage(page)).getViewport({ scale: 1 })));
  return new Map(pages.map((page, index) => [page, viewports[index]]));
}

const subjectOf = (kind: TAnnotationNote["kind"]): string =>
  kind === "rect" ? RECT_SUBJECT : kind === "page" ? PAGE_SUBJECT : PIN_SUBJECT;

/**
 * The notes as an XFDF document: page numbers from zero, the source file name, note IDs, authors,
 * dates and PDF coordinates. Comments are `text`, areas `square`; a resolved note gets a reply in
 * the Review state model with the state Completed.
 */
export async function serializeXFDF(
  notes: TAnnotationNote[],
  version: { name: string },
  pdf: TPdfDocumentLike
): Promise<string> {
  for (const note of notes)
    if (!Number.isInteger(note.page) || note.page < 1 || note.page > pdf.numPages)
      throw new AnnotationExportError("page_out_of_range", "A remark points at a page the PDF does not have.");
  const viewports = await viewportsOf(pdf, notes);
  const annots: string[] = [];
  for (const note of notes) {
    const viewport = viewports.get(note.page) as TPdfViewportLike;
    const rect = noteRect(note, viewport)
      .map((n) => Number(n.toFixed(6)))
      .join(",");
    const tag = note.kind === "rect" ? "square" : "text";
    const subject = subjectOf(note.kind);
    const attrs = `page="${note.page - 1}" rect="${rect}" name="${xml(note.id)}" title="${xml(note.author)}" subject="${subject}" date="${pdfDate(note.updated || note.date)}" creationdate="${pdfDate(note.date)}" flags="print" color="${note.kind === "rect" ? RECT_COLOR : COMMENT_COLOR}"`;
    annots.push(
      `<${tag} ${attrs}${tag === "text" ? ' icon="Comment" open="no"' : ' interior-color="#FFE13C" opacity="0.25" width="2" style="solid"'}><contents>${xml(note.comment)}</contents></${tag}>`
    );
    if (note.resolved)
      annots.push(
        `<text page="${note.page - 1}" rect="${rect}" name="${xml(note.id)}-review-state" title="${xml(note.author)}" date="${pdfDate(note.updated || note.date)}" creationdate="${pdfDate(note.updated || note.date)}" inreplyto="${xml(note.id)}" replytype="R" state="Completed" statemodel="Review" icon="Comment"><contents>Completed</contents></text>`
      );
  }
  const original = pdf.fingerprints?.[0];
  return `<?xml version="1.0" encoding="UTF-8"?>\n<xfdf xmlns="${XFDF_NAMESPACE}" xml:space="preserve"><f href="${xml(version.name)}"/>${original ? `<ids original="${xml(original)}" modified="${xml(pdf.fingerprints?.[1] || original)}"/>` : ""}<annots>${annots.join("")}</annots></xfdf>`;
}

/**
 * Reads the `text` and `square` annotations of an XFDF document (replies only give the Review
 * state). Pages come back 1-based, with the PDF rectangle in `pdfRect`; {@link decodeXFDF} turns it
 * into relative coordinates.
 */
export function parseXFDF(
  xmlText: string,
  Parser: TXmlParserConstructor | undefined = globalThis.DOMParser as TXmlParserConstructor | undefined
): TParsedAnnotationNote[] {
  if (!Parser) throw new AnnotationExportError("no_xml_parser", "No XML parser is available.");
  const doc = new Parser().parseFromString(xmlText, "application/xml");
  if (
    doc.getElementsByTagName("parsererror").length ||
    doc.documentElement?.localName !== "xfdf" ||
    doc.documentElement.namespaceURI !== XFDF_NAMESPACE
  )
    throw new AnnotationExportError("invalid_xfdf", "This is not a valid XFDF file.");
  const parent = doc.getElementsByTagNameNS(XFDF_NAMESPACE, "annots")[0];
  if (!parent) return [];
  const elements = Array.from(parent.childNodes).filter((n): n is Element => n.nodeType === 1);
  const states = new Map(
    elements
      .filter((e) => e.getAttribute("inreplyto"))
      .map((e) => [e.getAttribute("inreplyto"), e.getAttribute("state")])
  );
  return elements
    .filter((e) => !e.getAttribute("inreplyto") && ["text", "square"].includes(e.localName))
    .map((e) => {
      const rect = (e.getAttribute("rect") || "").split(",").map(Number);
      const page = Number(e.getAttribute("page"));
      if (
        rect.length !== 4 ||
        rect.some((n) => !Number.isFinite(n)) ||
        rect[0] >= rect[2] ||
        rect[1] >= rect[3] ||
        !Number.isInteger(page) ||
        page < 0
      )
        throw new AnnotationExportError("invalid_coordinates", "The XFDF file has invalid coordinates.");
      return {
        id: e.getAttribute("name") ?? "",
        page: page + 1,
        kind: e.localName === "square" ? "rect" : e.getAttribute("subject") === PAGE_SUBJECT ? "page" : "pin",
        pdfRect: rect,
        author: e.getAttribute("title") || "",
        comment: e.getElementsByTagNameNS(XFDF_NAMESPACE, "contents")[0]?.textContent || "",
        date: isoDate(e.getAttribute("creationdate") || e.getAttribute("date")),
        updated: isoDate(e.getAttribute("date")),
        resolved: states.get(e.getAttribute("name")) === "Completed" || e.getAttribute("state") === "Completed",
      };
    });
}

/** {@link parseXFDF} plus the conversion of each PDF rectangle into the page's relative coordinates. */
export async function decodeXFDF(
  xmlText: string,
  pdf: TPdfDocumentLike,
  Parser?: TXmlParserConstructor
): Promise<TParsedAnnotationNote[]> {
  const notes = parseXFDF(xmlText, Parser);
  for (const note of notes)
    if (note.page > pdf.numPages)
      throw new AnnotationExportError("page_out_of_range", "The XFDF file points at a page the PDF does not have.");
  const viewports = await viewportsOf(pdf, notes);
  for (const note of notes) {
    const v = viewports.get(note.page) as TPdfViewportLike;
    const pdfRect = note.pdfRect ?? [0, 0, 0, 0];
    // The prototype's convertToViewportRectangle (gone in pdf.js 6) is these two corner conversions
    const r = [
      ...v.convertToViewportPoint(pdfRect[0], pdfRect[1]),
      ...v.convertToViewportPoint(pdfRect[2], pdfRect[3]),
    ];
    const x = Math.min(r[0], r[2]) / v.width;
    const y = Math.min(r[1], r[3]) / v.height;
    const w = Math.abs(r[2] - r[0]) / v.width;
    const h = Math.abs(r[3] - r[1]) / v.height;
    if (note.kind === "rect") Object.assign(note, { x, y, w, h });
    else if (note.kind === "pin") Object.assign(note, { x: x + w / 2, y: y + h / 2 });
    delete note.pdfRect;
  }
  return notes;
}
