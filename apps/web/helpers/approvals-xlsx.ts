/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { strToU8, zipSync } from "fflate";
import type { TApprovalExportCell } from "@plane/utils";

export const XLSX_MIME_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet";

const ISO_DAY = /^(\d{4})-(\d{2})-(\d{2})$/;
const MIN_COLUMN_WIDTH = 8;
const MAX_COLUMN_WIDTH = 60;
// style ids of styles.xml: 0 plain, 1 header (bold, grey), 2 date
const STYLE_HEADER = 1;
const STYLE_DATE = 2;

/** Text for an XML element: escaped, without the control characters XML 1.0 does not allow */
const xmlText = (value: string): string =>
  // oxlint-disable-next-line no-control-regex -- control characters are exactly what is removed here
  value.replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F￾￿]/g, "").replace(/[&<>"]/g, (char) => {
    switch (char) {
      case "&":
        return "&amp;";
      case "<":
        return "&lt;";
      case ">":
        return "&gt;";
      default:
        return "&quot;";
    }
  });

/** A–Z, AA… for the column index (0 based) */
const columnName = (index: number): string => {
  let name = "";
  let n = index;
  while (n >= 0) {
    name = String.fromCharCode(65 + (n % 26)) + name;
    n = Math.floor(n / 26) - 1;
  }
  return name;
};

/** Days since 1899-12-30, how a spreadsheet stores a date */
const toExcelDate = (isoDay: string): number | undefined => {
  const match = ISO_DAY.exec(isoDay);
  if (!match) return undefined;
  const [, year, month, day] = match;
  return Date.UTC(Number(year), Number(month) - 1, Number(day)) / 86_400_000 + 25_569;
};

const textCell = (ref: string, value: string, style = 0): string =>
  `<c r="${ref}"${style ? ` s="${style}"` : ""} t="inlineStr"><is><t xml:space="preserve">${xmlText(value)}</t></is></c>`;

const numberCell = (ref: string, value: number, style = 0): string =>
  `<c r="${ref}"${style ? ` s="${style}"` : ""}><v>${value}</v></c>`;

const bodyCell = (ref: string, value: TApprovalExportCell, isDateColumn: boolean): string => {
  if (typeof value === "number") return Number.isFinite(value) ? numberCell(ref, value) : "";
  if (value === "") return "";
  if (isDateColumn) {
    const serial = toExcelDate(value);
    if (serial !== undefined) return numberCell(ref, serial, STYLE_DATE);
  }
  // text is stored as text, so a value such as "=1+1" is shown as it is and never calculated
  return textCell(ref, value);
};

const STYLES_XML = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><name val="Calibri"/></font></fonts>
<fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FFEDEFF2"/><bgColor indexed="64"/></patternFill></fill></fills>
<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>
<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
<cellXfs count="3">
<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>
<xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1"/>
<xf numFmtId="14" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>
</cellXfs>
<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>
</styleSheet>`;

const CONTENT_TYPES_XML = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>
</Types>`;

const ROOT_RELS_XML = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>
</Relationships>`;

const WORKBOOK_RELS_XML = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>
<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
</Relationships>`;

/** Sheet names are at most 31 characters and have no `\ / ? * [ ] :` */
const sheetName = (name: string): string =>
  name
    .replace(/[\\/?*[\]:]/g, " ")
    .trim()
    .slice(0, 31) || "Sheet1";

type TXlsxOptions = {
  /** The name of the one sheet */
  sheetName: string;
  /** The column whose ISO days (`2027-06-09`) are stored as dates */
  dateColumn?: number;
};

/**
 * A minimal Excel file (.xlsx) with one sheet: a bold header row that stays in view and has filter buttons, columns as
 * wide as their content, numbers as numbers and the days of one column as dates. Text is always stored as text, so
 * nothing in it is ever read as a formula.
 */
export const buildXlsx = (
  headers: string[],
  rows: TApprovalExportCell[][],
  { sheetName: name, dateColumn }: TXlsxOptions
): Uint8Array => {
  const columnCount = headers.length;
  const widths = headers.map((header) => header.length);
  rows.forEach((row) =>
    row.forEach((cell, column) => {
      widths[column] = Math.max(widths[column] ?? 0, String(cell).length);
    })
  );

  const headerRow = `<row r="1">${headers.map((header, column) => textCell(`${columnName(column)}1`, header, STYLE_HEADER)).join("")}</row>`;
  const bodyRows = rows
    .map((row, index) => {
      const r = index + 2;
      const cells = row.map((cell, column) => bodyCell(`${columnName(column)}${r}`, cell, column === dateColumn));
      return `<row r="${r}">${cells.join("")}</row>`;
    })
    .join("");
  const cols = widths
    .map((width, column) => {
      const w = Math.min(MAX_COLUMN_WIDTH, Math.max(MIN_COLUMN_WIDTH, width + 2));
      return `<col min="${column + 1}" max="${column + 1}" width="${w}" customWidth="1"/>`;
    })
    .join("");
  const lastRef = `${columnName(Math.max(columnCount - 1, 0))}${rows.length + 1}`;

  const sheetXml = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
<dimension ref="A1:${lastRef}"/>
<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>
<cols>${cols}</cols>
<sheetData>${headerRow}${bodyRows}</sheetData>
<autoFilter ref="A1:${lastRef}"/>
</worksheet>`;

  const workbookXml = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
<sheets><sheet name="${xmlText(sheetName(name))}" sheetId="1" r:id="rId1"/></sheets>
</workbook>`;

  return zipSync({
    "[Content_Types].xml": strToU8(CONTENT_TYPES_XML),
    "_rels/.rels": strToU8(ROOT_RELS_XML),
    "xl/workbook.xml": strToU8(workbookXml),
    "xl/_rels/workbook.xml.rels": strToU8(WORKBOOK_RELS_XML),
    "xl/styles.xml": strToU8(STYLES_XML),
    "xl/worksheets/sheet1.xml": strToU8(sheetXml),
  });
};
