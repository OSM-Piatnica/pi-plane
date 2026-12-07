/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

/** Where a remark on a document version points; a reply follows its parent. See `docs/annotations.md`. */
export type TDocumentAnnotationKind = "page" | "pin" | "rect" | "reply";

/**
 * A remark or reply on a page of a document version, as the API answers it. Coordinates are relative to the page (0
 * to 1, origin top left): `x`, `y` for a pin, all four for an area, all 0 for a page comment and a reply.
 */
export type TDocumentAnnotation = {
  id: string;
  document_version: string;
  parent: string | null;
  /** 1-based. */
  page: number;
  kind: TDocumentAnnotationKind;
  x: number;
  y: number;
  w: number;
  h: number;
  body: string;
  author: string | null;
  author_name: string;
  created_at: string;
  updated_at: string;
  edited_at: string | null;
  resolved_by: string | null;
  resolved_at: string | null;
};

/** A new remark: a page comment, a pin or an area. */
export type TDocumentAnnotationCreate =
  | { kind: "page"; page: number; body: string }
  | { kind: "pin"; page: number; x: number; y: number; body: string }
  | { kind: "rect"; page: number; x: number; y: number; w: number; h: number; body: string };

/** A version of a document the viewer can annotate: where it lives in the API, and whether it takes changes. */
export type TDocumentVersionRef = {
  workspaceSlug: string;
  projectId: string;
  documentId: string;
  /** Version number, 1, 2, ... */
  number: number;
  /** Only the latest version takes new remarks and changes; older versions are read-only. */
  isLatest: boolean;
};
