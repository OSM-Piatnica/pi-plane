<!--
Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
SPDX-License-Identifier: AGPL-3.0-only
See the LICENSE file for details.
-->

# Third-party notices

Pi-Plane is licensed under AGPL-3.0-only (see [LICENSE.txt](LICENSE.txt)). Most third-party packages it uses are listed with their licences in `pnpm-lock.yaml` and ship their licence files in `node_modules`. This file names the components that need a notice of their own because their files are shipped to the browser as they are, outside the JavaScript bundle, or because their licence asks for one.

## Document viewer (web)

The document viewer (`apps/web/components/document-viewer`, see [docs/document-viewer.md](docs/document-viewer.md)) loads these only when a PDF is opened. The web build copies the data files, together with their licence files, to `pdfjs/<version>/` next to the app's assets (`apps/web/vite-plugins/pdfjs-assets.ts`).

| Component                                                  | Version  | Licence                                    | Copyright                                           | Shipped as                                                                 |
| ---------------------------------------------------------- | -------- | ------------------------------------------ | --------------------------------------------------- | -------------------------------------------------------------------------- |
| [PDF.js](https://github.com/mozilla/pdf.js) (`pdfjs-dist`) | 6.5.438  | Apache-2.0                                 | Mozilla Foundation and contributors                 | lazily loaded script and worker; licence text at `pdfjs/<version>/LICENSE` |
| Adobe CMaps (in `pdfjs-dist/cmaps`)                        | as above | BSD-3-Clause                               | Adobe Systems Incorporated                          | `pdfjs/<version>/cmaps/`, licence in that folder                           |
| Foxit standard fonts (in `pdfjs-dist/standard_fonts`)      | as above | BSD-3-Clause (PDFium)                      | PDFium Authors                                      | `pdfjs/<version>/standard_fonts/`, `LICENSE_FOXIT`                         |
| Liberation fonts (in `pdfjs-dist/standard_fonts`)          | as above | GPL-2.0 with the Liberation font exception | Red Hat, Inc.                                       | `pdfjs/<version>/standard_fonts/`, `LICENSE_LIBERATION`                    |
| ICC profile (in `pdfjs-dist/iccs`)                         | as above | CC0-1.0                                    | none claimed                                        | `pdfjs/<version>/iccs/`, `LICENSE`                                         |
| OpenJPEG decoder (wasm, in `pdfjs-dist/wasm`)              | as above | BSD-2-Clause                               | OpenJPEG contributors; Mozilla Foundation           | `pdfjs/<version>/wasm/`, `LICENSE_OPENJPEG`, `LICENSE_PDFJS_OPENJPEG`      |
| JBIG2 decoder (wasm, from PDFium)                          | as above | BSD-3-Clause; Apache-2.0 for the wrapper   | PDFium Authors; Mozilla Foundation                  | `pdfjs/<version>/wasm/`, `LICENSE_JBIG2`, `LICENSE_PDFJS_JBIG2`            |
| qcms colour management (wasm)                              | as above | MIT                                        | Mozilla Corporation; Marti Maria                    | `pdfjs/<version>/wasm/`, `LICENSE_QCMS`, `LICENSE_PDFJS_QCMS`              |
| QuickJS (wasm, used by PDF.js only for document scripts)   | as above | MIT                                        | Fabrice Bellard, Charlie Gordon; Mozilla Foundation | `pdfjs/<version>/wasm/`, `LICENSE_QUICKJS`, `LICENSE_PDFJS_QUICKJS`        |

The viewer never runs scripts embedded in PDFs; QuickJS is shipped only because it is part of the PDF.js data folder.

### Apache License 2.0 notice for PDF.js

```
Copyright Mozilla Foundation and contributors

Licensed under the Apache License, Version 2.0 (the "License");
you may not use this file except in compliance with the License.
You may obtain a copy of the License at

    http://www.apache.org/licenses/LICENSE-2.0

Unless required by applicable law or agreed to in writing, software
distributed under the License is distributed on an "AS IS" BASIS,
WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
See the License for the specific language governing permissions and
limitations under the License.
```

PDF.js is used unmodified. The full licence text ships with the web build at `pdfjs/<version>/LICENSE` and in the npm package.

## "PDF with comments" export (web)

The "PDF with comments" export of document remarks (`packages/utils/src/annotations/annotated-pdf.ts`, see [docs/annotations.md](docs/annotations.md)) builds a copy of the PDF in the browser with pdf-lib. It is loaded with a dynamic `import()` the first time someone makes that export, as a separate chunk.

| Component                                                           | Version | Licence | Copyright                                   | Shipped as           |
| ------------------------------------------------------------------- | ------- | ------- | ------------------------------------------- | -------------------- |
| [pdf-lib](https://github.com/Hopding/pdf-lib) (`pdf-lib`)           | 1.17.1  | MIT     | 2019 Andrew Dillon                          | lazily loaded script |
| `@pdf-lib/standard-fonts` (dependency of pdf-lib)                   | 1.0.0   | MIT     | 2018 Andrew Dillon                          | in the same chunk    |
| `@pdf-lib/upng` (dependency of pdf-lib)                             | 1.0.1   | MIT     | 2017 Photopea                               | in the same chunk    |
| [pako](https://github.com/nodeca/pako) (dependency of pdf-lib)      | 1.0.11  | MIT     | 2014-2017 Vitaly Puzrin and Andrei Tuputcyn | in the same chunk    |
| [tslib](https://github.com/microsoft/tslib) (dependency of pdf-lib) | 1.14.1  | 0BSD    | Microsoft Corporation                       | in the same chunk    |

### MIT License notice for pdf-lib

```
MIT License

Copyright (c) 2019 Andrew Dillon

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

The dependencies above carry the same MIT text with their own copyright lines (tslib: the 0BSD licence, which asks for no notice); all are used unmodified and their licence files are in their npm packages.
