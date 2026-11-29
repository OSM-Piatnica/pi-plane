/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

// @vitest-environment happy-dom

import { PDFArray, PDFDict, PDFDocument, PDFHexString, PDFName, PDFString } from "pdf-lib";
import { describe, expect, it } from "vitest";
import {
  AnnotationExportError,
  annotatedPDF,
  decodeXFDF,
  isAreaLargeEnough,
  isoDate,
  normalizedPoint,
  noteRect,
  parseXFDF,
  pdfDate,
  rectangle,
  serializeXFDF,
} from "../src/annotations";
import type { TAnnotationNote, TPdfDocumentLike, TPdfViewportLike } from "../src/annotations";

const WIDTH = 595;
const HEIGHT = 842;

/** An unrotated A4 page at scale 1, as pdf.js describes it: PDF y grows upwards. */
const viewport: TPdfViewportLike = {
  width: WIDTH,
  height: HEIGHT,
  convertToPdfPoint: (x, y) => [x, HEIGHT - y],
  convertToViewportRectangle: (r) => [r[0], HEIGHT - r[1], r[2], HEIGHT - r[3]],
};

const fakePdf = (numPages = 2, fingerprints: (string | null)[] = ["abc123", null]): TPdfDocumentLike => ({
  numPages,
  fingerprints,
  getPage: async () => ({ getViewport: () => viewport }),
});

const NOTES: TAnnotationNote[] = [
  {
    id: "n1",
    page: 1,
    kind: "page",
    author: "Anna & Co",
    comment: "Check <title>\r\nnow",
    date: "2026-11-01T10:00:00.000Z",
    updated: "2026-11-02T11:30:15.000Z",
    resolved: false,
  },
  {
    id: "n2",
    page: 2,
    kind: "pin",
    x: 0.5,
    y: 0.25,
    author: "Jan",
    comment: 'Logo "too" small',
    date: "2026-11-03T08:00:00.000Z",
    resolved: true,
    updated: "2026-11-04T09:00:00.000Z",
  },
  {
    id: "n3",
    page: 1,
    kind: "rect",
    x: 0.1,
    y: 0.2,
    w: 0.3,
    h: 0.1,
    author: "Ewa",
    comment: "Kolor",
    date: "2026-11-05T12:00:00.000Z",
  },
];

// Produced by the prototype's own serializeXFDF (Studio opakowań v5, dist/annotation-export.js) for NOTES.
const PROTOTYPE_XFDF =
  '<?xml version="1.0" encoding="UTF-8"?>\n<xfdf xmlns="http://ns.adobe.com/xfdf/" xml:space="preserve"><f href="box v2.pdf"/><ids original="abc123" modified="abc123"/><annots><text page="0" rect="12,806,36,830" name="n1" title="Anna &amp; Co" subject="Komentarz do strony" date="D:20261102113015Z" creationdate="D:20261101100000Z" flags="print" color="#CF603C" icon="Comment" open="no"><contents>Check &lt;title&gt;&#13;\nnow</contents></text><text page="1" rect="285.5,619.5,309.5,643.5" name="n2" title="Jan" subject="Komentarz w punkcie" date="D:20261104090000Z" creationdate="D:20261103080000Z" flags="print" color="#CF603C" icon="Comment" open="no"><contents>Logo &quot;too&quot; small</contents></text><text page="1" rect="285.5,619.5,309.5,643.5" name="n2-review-state" title="Jan" date="D:20261104090000Z" creationdate="D:20261104090000Z" inreplyto="n2" replytype="R" state="Completed" statemodel="Review" icon="Comment"><contents>Completed</contents></text><square page="0" rect="59.5,589.4,238,673.6" name="n3" title="Ewa" subject="Zaznaczony obszar" date="D:20261105120000Z" creationdate="D:20261105120000Z" flags="print" color="#E1A821" interior-color="#FFE13C" opacity="0.25" width="2" style="solid"><contents>Kolor</contents></square></annots></xfdf>';

describe("pdfDate and isoDate", () => {
  it("writes UTC dates in PDF form and reads them back", () => {
    expect(pdfDate("2026-11-02T11:30:15.250Z")).toBe("D:20261102113015Z");
    expect(isoDate("D:20261102113015Z")).toBe("2026-11-02T11:30:15Z");
  });

  it("falls back to the current time for invalid values", () => {
    expect(pdfDate("not a date")).toMatch(/^D:\d{14}Z$/);
    expect(isoDate("garbage")).toMatch(/^\d{4}-\d\d-\d\dT/);
  });
});

describe("noteRect", () => {
  it("maps an area's corners into PDF space", () => {
    expect(noteRect(NOTES[2], viewport).map((n) => Number(n.toFixed(6)))).toEqual([59.5, 589.4, 238, 673.6]);
  });

  it("gives a pin a 24-point box centred on the point, and a page comment one at the top left", () => {
    expect(noteRect(NOTES[1], viewport)).toEqual([285.5, 619.5, 309.5, 643.5]);
    expect(noteRect(NOTES[0], viewport)).toEqual([12, 806, 36, 830]);
  });
});

describe("serializeXFDF", () => {
  it("produces exactly the prototype's XFDF", async () => {
    expect(await serializeXFDF(NOTES, { name: "box v2.pdf" }, fakePdf())).toBe(PROTOTYPE_XFDF);
  });

  it("leaves out the ids element when the PDF has no fingerprint", async () => {
    const xfdf = await serializeXFDF([], { name: "a.pdf" }, fakePdf(1, []));
    expect(xfdf).not.toContain("<ids");
    expect(xfdf).toContain("<annots></annots>");
  });

  it("refuses a note on a page the PDF does not have", async () => {
    await expect(serializeXFDF([{ ...NOTES[0], page: 3 }], { name: "a.pdf" }, fakePdf())).rejects.toMatchObject({
      code: "page_out_of_range",
    });
  });
});

describe("parseXFDF and decodeXFDF", () => {
  it("reads back kinds, pages, authors, text, dates and the Review state", () => {
    const notes = parseXFDF(PROTOTYPE_XFDF);
    expect(notes.map((n) => [n.id, n.page, n.kind, n.author, n.resolved])).toEqual([
      ["n1", 1, "page", "Anna & Co", false],
      ["n2", 2, "pin", "Jan", true],
      ["n3", 1, "rect", "Ewa", false],
    ]);
    expect(notes[0].comment).toBe("Check <title>\r\nnow");
    expect(notes[0].date).toBe("2026-11-01T10:00:00Z");
    expect(notes[0].updated).toBe("2026-11-02T11:30:15Z");
  });

  it("turns PDF rectangles back into relative coordinates", async () => {
    const [page, pin, area] = await decodeXFDF(PROTOTYPE_XFDF, fakePdf());
    expect(page.x).toBeUndefined();
    expect(pin.x).toBeCloseTo(0.5);
    expect(pin.y).toBeCloseTo(0.25);
    expect([area.x, area.y, area.w, area.h].map((n) => Number(n?.toFixed(6)))).toEqual([0.1, 0.2, 0.3, 0.1]);
    expect(area.pdfRect).toBeUndefined();
  });

  it("rejects XML that is not XFDF and invalid coordinates", () => {
    expect(() => parseXFDF("<root/>")).toThrow(AnnotationExportError);
    const bad = PROTOTYPE_XFDF.replace('rect="12,806,36,830"', 'rect="36,806,12,830"');
    expect(() => parseXFDF(bad)).toThrow(/coordinates/);
  });

  it("refuses an XFDF note beyond the last page", async () => {
    await expect(decodeXFDF(PROTOTYPE_XFDF, fakePdf(1))).rejects.toMatchObject({ code: "page_out_of_range" });
  });
});

/** A two-page PDF that already carries one annotation of its own, as a reviewer's PDF might. */
const sourcePdf = async (): Promise<Uint8Array> => {
  const doc = await PDFDocument.create();
  const first = doc.addPage([WIDTH, HEIGHT]);
  doc.addPage([WIDTH, HEIGHT]);
  const existing = doc.context.register(
    doc.context.obj({
      Type: "Annot",
      Subtype: "Text",
      Rect: [100, 100, 124, 124],
      NM: PDFHexString.fromText("existing"),
      Contents: PDFHexString.fromText("Already here"),
    })
  );
  first.node.set(PDFName.of("Annots"), doc.context.obj([existing]));
  return doc.save();
};

const annotsOf = (doc: PDFDocument, index: number): PDFDict[] => {
  const annots = doc.getPages()[index].node.lookupMaybe(PDFName.of("Annots"), PDFArray);
  if (!annots) return [];
  return annots.asArray().map((ref) => doc.context.lookup(ref, PDFDict));
};

const text = (dict: PDFDict, key: string): string | undefined => {
  const value = dict.get(PDFName.of(key));
  if (value instanceof PDFHexString || value instanceof PDFString) return value.decodeText();
  return value?.toString();
};

describe("annotatedPDF", () => {
  it("adds Text and Square annotations with appearance streams and keeps those already in the PDF", async () => {
    const source = await sourcePdf();
    const before = source.slice();
    const out = await annotatedPDF(source, PROTOTYPE_XFDF);
    expect(source).toEqual(before);

    const doc = await PDFDocument.load(out);
    const first = annotsOf(doc, 0);
    const second = annotsOf(doc, 1);
    expect(first.map((a) => text(a, "NM"))).toEqual(["existing", "n1", "n3"]);
    expect(second.map((a) => text(a, "NM"))).toEqual(["n2", "n2-review-state"]);

    const [, pageNote, area] = first;
    expect(text(pageNote, "Subtype")).toBe("/Text");
    expect(text(area, "Subtype")).toBe("/Square");
    expect(text(pageNote, "T")).toBe("Anna & Co");
    expect(text(pageNote, "Contents")).toBe("Check <title>\rnow");
    expect(text(pageNote, "Subj")).toBe("Komentarz do strony");
    expect(text(area, "CreationDate")).toBe("D:20261105120000Z");
    expect(area.get(PDFName.of("AP"))).toBeInstanceOf(PDFDict);

    const review = second[1];
    expect(text(review, "State")).toBe("Completed");
    expect(text(review, "StateModel")).toBe("Review");
    expect(review.get(PDFName.of("IRT"))?.toString()).toBe(doc.getPages()[1].node.Annots()?.get(0).toString());
  });

  it("never doubles the remarks when the export is repeated from the original", async () => {
    const source = await sourcePdf();
    await annotatedPDF(source, PROTOTYPE_XFDF);
    const doc = await PDFDocument.load(await annotatedPDF(source, PROTOTYPE_XFDF));
    expect(annotsOf(doc, 0)).toHaveLength(3);
  });

  it("refuses a note on a page the PDF does not have", async () => {
    const doc = await PDFDocument.create();
    doc.addPage();
    await expect(annotatedPDF(await doc.save(), PROTOTYPE_XFDF)).rejects.toMatchObject({ code: "page_out_of_range" });
  });
});

describe("drawing helpers", () => {
  it("clamps a pointer position to the page", () => {
    const box = { left: 10, top: 20, width: 200, height: 100 };
    expect(normalizedPoint(box, 110, 70)).toEqual({ x: 0.5, y: 0.5 });
    expect(normalizedPoint(box, 0, 500)).toEqual({ x: 0, y: 1 });
  });

  it("spans a rectangle from two corners in any order and drops tiny ones", () => {
    const r = rectangle({ x: 0.6, y: 0.1 }, { x: 0.2, y: 0.4 });
    expect(r.x).toBeCloseTo(0.2);
    expect(r.w).toBeCloseTo(0.4);
    expect(r.h).toBeCloseTo(0.3);
    expect(isAreaLargeEnough(r)).toBe(true);
    expect(isAreaLargeEnough({ x: 0, y: 0, w: 0.001, h: 0.5 })).toBe(false);
  });
});
