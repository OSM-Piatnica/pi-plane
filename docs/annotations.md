<!--
Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
SPDX-License-Identifier: AGPL-3.0-only
See the LICENSE file for details.
-->

# Annotations

Reviewers leave **remarks** on a version of a document: a comment on a page, a comment at a point, or a marked
area. Remarks can be answered, edited, resolved and reopened, and exported as XFDF or as a "PDF with comments". The
behaviour follows the Studio opakowań v5 prototype (roadmap step C3, [workflow roadmap](plans/workflow-roadmap.md),
section 4).

> **Status (C3): no screen opens it yet.** The API and the viewer component (`DocumentVersionViewer`) are complete,
> but nothing in the app lists documents of the [document store](document-store.md) yet. The acceptance panel (C4)
> and the Approvals app (C6) will open versions with it, and SharePoint files in the attachment list (B5) can too.

## What remarks belong to

- A remark belongs to **one version of one document** in the [document store](document-store.md) and to one page
  of it. It never moves to the next version: a new version starts without remarks.
- Only **PDF** versions take remarks, as in the prototype. Images and other files open in the plain viewer.
- Only the **latest version** takes new remarks and changes. Older versions show their remarks read-only (they
  can still be exported). Compare panels show the other version's remarks read-only.

### Why not on plain work item attachments

The [document viewer](document-viewer.md) also opens work item attachments. They get no remarks:

- an attachment has no versions, so a remark could not stay with the exact file it was written on once someone
  uploads a corrected file; acceptance reviews a version, and its remarks must not drift;
- the roadmap's model ties `Annotation` to a document version, and acceptance (C1) counts open remarks per version;
  a second owner (attachments) would double the permission and counting rules for no reviewer need;
- files that need review belong in the document store; B5 brings SharePoint files into the attachment list as
  documents, with remarks, if that is wanted.

## In the viewer

Under the preview:

- **Browse** scrolls the page; clicking a marker selects its remark in the list.
- **Comment at a point**: click a place on the page, then write the remark.
- **Mark an area**: drag a rectangle (tiny drags are ignored), then write the remark.
- **Page comment**: a remark on the whole page, with no marker.
- The **remarks of the current page** are listed with author, date, kind, "edited" and "resolved"; each has
  Reply, Resolve or Reopen, and for its author Edit and Remove. Replies are listed under their remark.
- **Export XFDF** and **PDF with comments** download the remarks of all pages of the version.

Markers use coordinates relative to the page (0 to 1), so they follow zoom and window size. Pins are terracotta
circles, areas amber boxes, as in the prototype; resolved remarks are faded.

## Who may do what

- **Read** remarks: everyone who may see the document (see [document store](document-store.md); restricted guests
  see only the documents of their own work items).
- **Add** remarks and replies: the same people, guests included. Reviewers can be guests (roadmap decision 3); unlike
  uploading, commenting is open to them.
- **Edit** the text: only its author. The place of a remark never changes.
- **Resolve and reopen**: admins and members any remark, guests only their own. Replies are not resolved.
- **Remove**: the author or a project admin. Removing a remark removes its replies (soft delete).

The prototype has no accounts; these rules are this implementation's.

## Exports

Both exports are built in the browser by `packages/utils/src/annotations/`, a port of the prototype's
`dist/annotation-export.js` with the same function boundaries (`pdfDate`, `isoDate`, `noteRect`, `serializeXFDF`,
`parseXFDF`, `decodeXFDF`, `annotatedPDF`, `downloadExport`). A test checks that `serializeXFDF` gives the
prototype's output byte for byte.

- **XFDF** (`<file>-v<n>-<suffix>.xfdf`): the remarks in XML Forms Data Format (ISO 19444): the source file name,
  the PDF's fingerprints, zero-based page numbers, PDF coordinates, IDs, authors, creation and change dates.
  Comments are `text`, areas `square`; a resolved remark gets a reply in the Review state model with the state
  Completed. The subjects are the prototype's Polish ones ("Komentarz do strony", "Komentarz w punkcie",
  "Zaznaczony obszar"): reading an XFDF file back tells page comments from pins by them.
- **PDF with comments** (`<file>-v<n>-<suffix>.pdf`): a new copy of the original PDF with the remarks as standard
  annotations (PDF 32000-1, 12.5): `Text` for comments, `Square` for areas, each with an appearance stream, not
  flattened into the page. Resolved remarks get a Review / Completed reply. **It always starts from the original
  bytes**, fetched again from the store, so the stored file never changes and exporting twice never doubles the
  remarks. **Annotations already in the uploaded PDF are kept.**

Replies are not exported (the prototype has none). pdf-lib (MIT, see
[THIRD-PARTY-NOTICES.md](../THIRD-PARTY-NOTICES.md)) is loaded with a dynamic `import()` only when someone makes a
"PDF with comments"; pdf.js is used to read page geometry, as in the viewer.

Differences from the prototype's export code: the Review state of a resolved remark is written as text strings
(`/State (Completed)`, as PDF 32000-1 Table 172 defines it) rather than as names; and pdf.js 6 dropped
`convertToViewportRectangle`, so `decodeXFDF` converts the two corners with `convertToViewportPoint`.

## History

When the document belongs to a work item, every change is written to the work item's activity ("added a remark on
page 2 of Box.pdf (version 3)"): added, replied, edited, resolved, reopened, removed. No notifications are sent
yet (C5).

## For acceptance (C1)

Decision 2 of the roadmap lets a request for corrections go without a comment when the version has at least one
open remark. `plane.utils.document_annotations` answers that:

```python
from plane.utils.document_annotations import has_open_annotations, open_annotation_count

open_annotation_count(version)  # int
has_open_annotations(version)  # bool
```

`version` may be a `DocumentVersion`, its ID, or anything with a `document_version_id` (acceptance's
`ApprovalVersion`). A remark is open while it is not resolved; replies do not count; removed remarks do not count.
C1's `open_annotation_count` stub in `plane/utils/approval/service.py` can return
`document_annotations.open_annotation_count(version)` directly.

## API

All under `/api/workspaces/<slug>/projects/<project id>/documents/<document id>/versions/<number>/annotations/`.

| Method and path      | What it does                                                                                                            |
| -------------------- | ----------------------------------------------------------------------------------------------------------------------- |
| `GET /`              | The remarks and replies of the version, by page, then oldest first.                                                     |
| `POST /`             | A remark: `{"kind": "page" \| "pin" \| "rect", "page", "x"?, "y"?, "w"?, "h"?, "body"}`; a reply: `{"parent", "body"}`. |
| `PATCH <id>/`        | `{"body"}`: change the text (author only).                                                                              |
| `DELETE <id>/`       | Remove a remark with its replies, or a reply (author or project admin).                                                 |
| `POST <id>/resolve/` | Resolve a remark.                                                                                                       |
| `POST <id>/reopen/`  | Reopen it.                                                                                                              |

A remark answers `id`, `document_version`, `parent`, `page` (from 1), `kind` (`page`, `pin`, `rect`, `reply`),
`x`, `y`, `w`, `h` (relative, origin top left; 0 where unused), `body` (at most 2,000 characters), `author`,
`author_name`, `created_at`, `updated_at`, `edited_at`, `resolved_by`, `resolved_at`.

Errors answer `{"error", "error_code"}`: `invalid_kind`, `invalid_page`, `invalid_coordinates`, `invalid_body`,
`invalid_parent` (404), `not_annotatable` (not a PDF), `version_read_only` (409, an older version), `forbidden`
(403), `not_found` (404).

## For developers

- Model: `apps/api/plane/db/models/document_annotation.py` (`DocumentAnnotation`), migration
  `0171_document_annotation`. Rows, not the prototype's XFDF text, so they can be counted and queried.
- Rules: `apps/api/plane/utils/document_annotations.py`; views: `apps/api/plane/app/views/document/annotation.py`;
  activity: `annotation_activity` in `apps/api/plane/bgtasks/issue_activities_task.py`.
- Export logic: `packages/utils/src/annotations/` (tests: `packages/utils/tests/annotations.spec.ts`).
- Web: `apps/web/components/document-annotations/` (`DocumentVersionViewer`, overlay, panel, export),
  `apps/web/store/document-annotation.store.ts`, `apps/web/services/document/document-annotation.service.ts`;
  activity entry `actions/annotation.tsx` (tests: `apps/web/tests/unit/document-annotations.test.ts`).
- Using the viewer: pass the version's `TDocumentSource` (for example the download endpoint with
  `?disposition=inline` as `url`) and a `TDocumentVersionRef` (`workspaceSlug`, `projectId`, `documentId`,
  `number`, `isLatest`); `compareWith` takes other versions in the same shape.
- API tests: `apps/api/plane/tests/unit/utils/test_document_annotations.py`,
  `apps/api/plane/tests/contract/app/test_document_annotations_app.py`.
