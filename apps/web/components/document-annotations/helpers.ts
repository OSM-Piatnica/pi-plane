/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { TDocumentAnnotation, TDocumentAnnotationCreate, TDocumentVersionRef } from "@plane/types";
import type { TAnnotationNote } from "@plane/utils";
import type { TAnnotationDraft } from "./types";

type TNewAnnotationDraft = Extract<TAnnotationDraft, { mode: "new" }>;

/** The store's key of a document version. */
export const versionKey = (version: Pick<TDocumentVersionRef, "documentId" | "number">): string =>
  `${version.documentId}:${version.number}`;

export const isRemark = (annotation: TDocumentAnnotation): boolean => annotation.parent === null;

export const isResolved = (annotation: TDocumentAnnotation): boolean => annotation.resolved_at !== null;

/** The remarks of one page (not replies), oldest first. */
export const remarksOnPage = (annotations: TDocumentAnnotation[], page: number): TDocumentAnnotation[] =>
  annotations.filter((annotation) => isRemark(annotation) && annotation.page === page);

/** The replies of each remark, oldest first, by the remark's ID. */
export const repliesByRemark = (annotations: TDocumentAnnotation[]): Map<string, TDocumentAnnotation[]> => {
  const replies = new Map<string, TDocumentAnnotation[]>();
  for (const annotation of annotations) {
    if (annotation.parent === null) continue;
    const list = replies.get(annotation.parent) ?? [];
    list.push(annotation);
    replies.set(annotation.parent, list);
  }
  return replies;
};

export const openRemarkCount = (annotations: TDocumentAnnotation[]): number =>
  annotations.filter((annotation) => isRemark(annotation) && !isResolved(annotation)).length;

/**
 * The remarks as the XFDF and "PDF with comments" exports take them (the Studio prototype's notes). Replies are left
 * out: the prototype has none, and the exports keep its output.
 */
export const toExportNotes = (annotations: TDocumentAnnotation[]): TAnnotationNote[] =>
  annotations.filter(isRemark).map((annotation) => {
    const kind = annotation.kind === "reply" ? "page" : annotation.kind;
    const note: TAnnotationNote = {
      id: annotation.id,
      page: annotation.page,
      kind,
      author: annotation.author_name,
      comment: annotation.body,
      date: annotation.created_at,
      updated: annotation.updated_at,
      resolved: isResolved(annotation),
    };
    if (kind === "pin" || kind === "rect") Object.assign(note, { x: annotation.x, y: annotation.y });
    if (kind === "rect") Object.assign(note, { w: annotation.w, h: annotation.h });
    return note;
  });

/** The body of the request that adds a drawn remark. */
export const draftToCreate = (draft: TNewAnnotationDraft, body: string): TDocumentAnnotationCreate => {
  if (draft.kind === "page") return { kind: "page", page: draft.page, body };
  if (draft.kind === "pin") return { kind: "pin", page: draft.page, x: draft.x, y: draft.y, body };
  return { kind: "rect", page: draft.page, x: draft.x, y: draft.y, w: draft.w, h: draft.h, body };
};

/** The name of an export of a file: its name without the extension, then the suffix and the new extension. */
export const exportFileName = (sourceName: string, suffix: string, extension: string): string => {
  const dot = sourceName.lastIndexOf(".");
  const base = dot > 0 ? sourceName.slice(0, dot) : sourceName;
  return `${base}${suffix}.${extension}`;
};
