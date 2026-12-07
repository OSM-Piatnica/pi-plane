/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

/** "view" is Browse mode (the page scrolls, markers open their remark); "pin" and "rect" draw. */
export type TAnnotationTool = "view" | "pin" | "rect";

/** The remark being written: a new one with its place, or an existing one whose text is edited. */
export type TAnnotationDraft =
  | { mode: "new"; kind: "page"; page: number }
  | { mode: "new"; kind: "pin"; page: number; x: number; y: number }
  | { mode: "new"; kind: "rect"; page: number; x: number; y: number; w: number; h: number }
  | { mode: "edit"; annotationId: string; page: number; body: string };
