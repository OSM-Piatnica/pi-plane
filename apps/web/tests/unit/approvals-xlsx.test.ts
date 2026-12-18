/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { strFromU8, unzipSync } from "fflate";
import { describe, expect, it } from "vitest";
import { buildXlsx } from "@/helpers/approvals-xlsx";

const open = (bytes: Uint8Array) => {
  const files = unzipSync(bytes);
  return Object.fromEntries(Object.entries(files).map(([name, content]) => [name, strFromU8(content)]));
};

describe("buildXlsx", () => {
  const headers = ["Key", "Name", "Version", "Due"];
  const rows = [
    ["OPK-1", "Etykieta: Jogurt & <Łąkowy>", 2, "2026-12-14"],
    ["OPK-2", '=HYPERLINK("http://x")', "", ""],
  ];

  it("is a zip with the parts of a workbook", () => {
    const parts = open(buildXlsx(headers, rows, { sheetName: "Wszystkie", dateColumn: 3 }));
    expect(Object.keys(parts).toSorted()).toEqual([
      "[Content_Types].xml",
      "_rels/.rels",
      "xl/_rels/workbook.xml.rels",
      "xl/styles.xml",
      "xl/workbook.xml",
      "xl/worksheets/sheet1.xml",
    ]);
    expect(parts["xl/workbook.xml"]).toContain('<sheet name="Wszystkie"');
  });

  it("writes text as escaped text, so a formula is never calculated", () => {
    const sheet = open(buildXlsx(headers, rows, { sheetName: "S", dateColumn: 3 }))["xl/worksheets/sheet1.xml"];
    expect(sheet).toContain("Etykieta: Jogurt &amp; &lt;Łąkowy&gt;");
    expect(sheet).toContain('t="inlineStr"><is><t xml:space="preserve">=HYPERLINK(&quot;http://x&quot;)</t>');
    expect(sheet).not.toContain("<f>");
  });

  it("writes numbers as numbers, the day column as dates and leaves empty cells out", () => {
    const sheet = open(buildXlsx(headers, rows, { sheetName: "S", dateColumn: 3 }))["xl/worksheets/sheet1.xml"];
    expect(sheet).toContain('<c r="C2"><v>2</v></c>');
    // 2026-12-14 is day 46 370 since 1899-12-30
    expect(sheet).toContain('<c r="D2" s="2"><v>46370</v></c>');
    expect(sheet).not.toContain('r="C3"');
    expect(sheet).not.toContain('r="D3"');
  });

  it("keeps the header in view with filter buttons and bold cells", () => {
    const sheet = open(buildXlsx(headers, rows, { sheetName: "S" }))["xl/worksheets/sheet1.xml"];
    expect(sheet).toContain('state="frozen"');
    expect(sheet).toContain('<autoFilter ref="A1:D3"/>');
    expect(sheet).toContain('<c r="A1" s="1" t="inlineStr">');
  });

  it("cleans the sheet name and the characters XML does not allow", () => {
    const parts = open(buildXlsx(["A"], [["a\u0000b"]], { sheetName: "Wszystkie/Moje: [x] ?" }));
    expect(parts["xl/workbook.xml"]).toContain('name="Wszystkie Moje   x"');
    expect(parts["xl/worksheets/sheet1.xml"]).toContain(">ab</t>");
  });
});
