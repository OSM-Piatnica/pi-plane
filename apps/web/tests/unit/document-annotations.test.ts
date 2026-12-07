/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { beforeEach, describe, expect, it, vi } from "vitest";
import type { TDocumentAnnotation, TDocumentVersionRef } from "@plane/types";
import {
  draftToCreate,
  exportFileName,
  openRemarkCount,
  remarksOnPage,
  repliesByRemark,
  toExportNotes,
  versionKey,
} from "@/components/document-annotations/helpers";
import { DocumentAnnotationStore } from "@/store/document-annotation.store";

const service = vi.hoisted(() => ({
  list: vi.fn(),
  create: vi.fn(),
  edit: vi.fn(),
  setResolved: vi.fn(),
  remove: vi.fn(),
}));

vi.mock("@/services/document/document-annotation.service", () => ({
  DocumentAnnotationService: class {
    list = service.list;
    create = service.create;
    edit = service.edit;
    setResolved = service.setResolved;
    remove = service.remove;
  },
}));

const annotation = (overrides: Partial<TDocumentAnnotation> = {}): TDocumentAnnotation => ({
  id: "a1",
  document_version: "v1",
  parent: null,
  page: 1,
  kind: "pin",
  x: 0.5,
  y: 0.25,
  w: 0,
  h: 0,
  body: "Logo too small",
  author: "u1",
  author_name: "Anna",
  created_at: "2026-11-01T10:00:00Z",
  updated_at: "2026-11-02T10:00:00Z",
  edited_at: null,
  resolved_by: null,
  resolved_at: null,
  ...overrides,
});

const version: TDocumentVersionRef = {
  workspaceSlug: "ws",
  projectId: "p1",
  documentId: "d1",
  number: 2,
  isLatest: true,
};

describe("document annotation helpers", () => {
  const list = [
    annotation({ id: "a1", page: 1 }),
    annotation({ id: "a2", page: 2, kind: "rect", w: 0.2, h: 0.1, resolved_at: "2026-11-03T10:00:00Z" }),
    annotation({ id: "r1", page: 1, kind: "reply", parent: "a1", x: 0, y: 0 }),
    annotation({ id: "a3", page: 1, kind: "page", x: 0, y: 0 }),
  ];

  it("lists the remarks of a page without replies, and the replies by remark", () => {
    expect(remarksOnPage(list, 1).map((a) => a.id)).toEqual(["a1", "a3"]);
    expect(
      repliesByRemark(list)
        .get("a1")
        ?.map((a) => a.id)
    ).toEqual(["r1"]);
  });

  it("counts open remarks only", () => {
    expect(openRemarkCount(list)).toBe(2);
  });

  it("turns remarks into the notes of the XFDF export, leaving out replies", () => {
    const notes = toExportNotes(list);
    expect(notes.map((n) => n.id)).toEqual(["a1", "a2", "a3"]);
    expect(notes[0]).toEqual({
      id: "a1",
      page: 1,
      kind: "pin",
      x: 0.5,
      y: 0.25,
      author: "Anna",
      comment: "Logo too small",
      date: "2026-11-01T10:00:00Z",
      updated: "2026-11-02T10:00:00Z",
      resolved: false,
    });
    expect(notes[1]).toMatchObject({ kind: "rect", w: 0.2, h: 0.1, resolved: true });
    expect(notes[2].x).toBeUndefined();
  });

  it("builds the request of a drawn remark with only its own coordinates", () => {
    expect(draftToCreate({ mode: "new", kind: "page", page: 3 }, "Text")).toEqual({
      kind: "page",
      page: 3,
      body: "Text",
    });
    expect(draftToCreate({ mode: "new", kind: "pin", page: 1, x: 0.1, y: 0.2 }, "T")).toEqual({
      kind: "pin",
      page: 1,
      x: 0.1,
      y: 0.2,
      body: "T",
    });
  });

  it("names exports after the source file", () => {
    expect(exportFileName("Box front.pdf", "-v2-comments", "xfdf")).toBe("Box front-v2-comments.xfdf");
    expect(exportFileName("noext", "-v1-uwagi", "pdf")).toBe("noext-v1-uwagi.pdf");
    expect(versionKey(version)).toBe("d1:2");
  });
});

describe("DocumentAnnotationStore", () => {
  let store: DocumentAnnotationStore;

  beforeEach(() => {
    vi.clearAllMocks();
    store = new DocumentAnnotationStore();
  });

  it("keeps the remarks of each version and updates them in place", async () => {
    service.list.mockResolvedValue([annotation()]);
    await store.fetchAnnotations(version);
    expect(store.getAnnotations(version)?.map((a) => a.id)).toEqual(["a1"]);
    expect(store.getAnnotations({ documentId: "d1", number: 1 })).toBeUndefined();

    service.create.mockResolvedValue(annotation({ id: "r1", parent: "a1", kind: "reply" }));
    await store.reply(version, "a1", "Yes");
    expect(service.create).toHaveBeenCalledWith(version, { parent: "a1", body: "Yes" });

    service.setResolved.mockResolvedValue(annotation({ resolved_at: "2026-11-05T00:00:00Z" }));
    await store.setResolved(version, "a1", true);
    expect(store.getAnnotations(version)?.find((a) => a.id === "a1")?.resolved_at).toBe("2026-11-05T00:00:00Z");
  });

  it("drops a removed remark together with its replies", async () => {
    service.list.mockResolvedValue([annotation(), annotation({ id: "r1", parent: "a1", kind: "reply" })]);
    await store.fetchAnnotations(version);
    service.remove.mockResolvedValue(undefined);
    await store.removeAnnotation(version, "a1");
    expect(store.getAnnotations(version)).toEqual([]);
  });

  it("leaves the list unchanged when saving fails", async () => {
    service.list.mockResolvedValue([annotation()]);
    await store.fetchAnnotations(version);
    service.edit.mockRejectedValue({ error_code: "forbidden" });
    await expect(store.editAnnotation(version, "a1", "x")).rejects.toEqual({ error_code: "forbidden" });
    expect(store.getAnnotations(version)?.[0].body).toBe("Logo too small");
  });
});
