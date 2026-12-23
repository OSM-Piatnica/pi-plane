/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { Document, Page, renderToBuffer } from "@react-pdf/renderer";
import { Html } from "react-pdf-html";
import { describe, expect, it } from "vitest";

// The page export turns the editor's HTML into a PDF with react-pdf-html, which parses it with node-html-parser and
// matches the stylesheet's selectors through css-select. The dependency overrides in pnpm-workspace.yaml pin the
// libraries below them, and a pin that breaks the parsing shows up as a render that throws.
const STYLESHEET = {
  "h1.page-title": { fontSize: 24 },
  "h1:not(.page-title)": { fontSize: 20 },
  "ul > li": { marginBottom: 2 },
  "*:not(.courier, .courier-bold)": { fontFamily: "Helvetica" },
  ".courier": { fontFamily: "Courier" },
  "table td": { padding: 4 },
};

const HTML = `
<h1 class="page-title">A title</h1>
<h1>A heading</h1>
<p>Text with <strong>bold</strong>, <em>italic</em> and a <a href="https://example.com">link</a>.</p>
<ul><li>one</li><li>two<ul><li>nested</li></ul></li></ul>
<ol><li>first</li><li>second</li></ol>
<pre class="courier"><code>const a = 1;</code></pre>
<blockquote>A quote</blockquote>
<table><tr><td>cell</td><td>cell 2</td></tr></table>
<hr />
`;

const render = (html: string) =>
  renderToBuffer(
    <Document>
      <Page size="A4">
        <Html stylesheet={STYLESHEET}>{html}</Html>
      </Page>
    </Document>
  );

describe("react-pdf-html with the pinned dependencies", () => {
  it("renders the editor's HTML to a PDF", async () => {
    const pdf = await render(HTML);
    expect(pdf.subarray(0, 5).toString()).toBe("%PDF-");
    expect(pdf.length).toBeGreaterThan(1000);
  });

  it("renders an empty page", async () => {
    const pdf = await render("");
    expect(pdf.subarray(0, 5).toString()).toBe("%PDF-");
  });
});
