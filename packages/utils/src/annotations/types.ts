/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

/** Page comment (no position), comment at a point, or a marked area. */
export type TAnnotationKind = "page" | "pin" | "rect";

/**
 * One remark as the export functions see it: the shape of the Studio opakowań v5 prototype's
 * notes. Coordinates are relative to the page (0 to 1, origin top left): `x`, `y` for a pin, and
 * `x`, `y`, `w`, `h` for an area; a page comment has none. Dates are ISO 8601 strings.
 */
export type TAnnotationNote = {
  id: string;
  /** 1-based page number. */
  page: number;
  kind: TAnnotationKind;
  x?: number;
  y?: number;
  w?: number;
  h?: number;
  /** Display name of the author. */
  author: string;
  comment: string;
  /** Created at. */
  date: string;
  /** Last changed at (edit, resolve, reopen); `date` when missing. */
  updated?: string;
  resolved?: boolean;
};

/** A note read back from XFDF, before its PDF rectangle is turned into relative coordinates. */
export type TParsedAnnotationNote = Omit<TAnnotationNote, "x" | "y" | "w" | "h" | "updated"> & {
  updated: string;
  resolved: boolean;
  /** `[x1, y1, x2, y2]` in PDF user space. */
  pdfRect?: number[];
  x?: number;
  y?: number;
  w?: number;
  h?: number;
};

/** The part of a pdf.js `PageViewport` the conversions need. */
export type TPdfViewportLike = {
  width: number;
  height: number;
  convertToPdfPoint: (x: number, y: number) => number[];
  /** pdf.js 6 dropped `convertToViewportRectangle`; a rectangle is converted corner by corner. */
  convertToViewportPoint: (x: number, y: number) => number[];
};

/** The part of a pdf.js `PDFDocumentProxy` the conversions need. */
export type TPdfDocumentLike = {
  numPages: number;
  fingerprints?: ReadonlyArray<string | null | undefined>;
  getPage: (page: number) => Promise<{ getViewport: (options: { scale: number }) => TPdfViewportLike }>;
};

/** A constructor of an XML parser; the browser's `DOMParser` by default. */
export type TXmlParserConstructor = new () => { parseFromString: (text: string, type: "application/xml") => Document };

export type TAnnotationExportErrorCode = "page_out_of_range" | "invalid_xfdf" | "invalid_coordinates" | "no_xml_parser";

/** Why an export or an XFDF import failed; `code` is stable, the message is English. */
export class AnnotationExportError extends Error {
  readonly code: TAnnotationExportErrorCode;

  constructor(code: TAnnotationExportErrorCode, message: string) {
    super(message);
    this.name = "AnnotationExportError";
    this.code = code;
  }
}
