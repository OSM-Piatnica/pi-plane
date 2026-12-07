/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { describe, expect, it, vi } from "vitest";
import type { TIssueAttachment } from "@plane/types";
import {
  attachmentToAnnotatedVersion,
  createAttachmentUploadApi,
  getAttachmentVersionRef,
  getBreadcrumbs,
  getSharePointAttachmentErrorMessage,
  isSharePointAttachment,
  looksLikeSharePointAddress,
} from "@/helpers/sharepoint-attachment";

const attachment = (overrides: Partial<TIssueAttachment> = {}): TIssueAttachment => ({
  id: "a1",
  attributes: { name: "Label.pdf", size: 10, type: "application/pdf" },
  asset_url: "/api/assets/v2/x/",
  issue_id: "i1",
  updated_at: "",
  updated_by: "",
  created_by: "",
  source: "sharepoint",
  document_id: "d1",
  document_version: 3,
  web_url: "https://contoso.sharepoint.com/x",
  ...overrides,
});

const project = { workspaceSlug: "ws", projectId: "p1" };
const t = (key: string) => (key === "sharepoint_attachments.errors.outside_library" ? "outside" : key);

describe("sharepoint attachments", () => {
  it("tells the two kinds apart, and an answer without a source is native", () => {
    expect(isSharePointAttachment(attachment())).toBe(true);
    expect(isSharePointAttachment(attachment({ source: "native" }))).toBe(false);
    expect(isSharePointAttachment(attachment({ source: undefined }))).toBe(false);
  });

  it("builds the version of the document the attachment shows, always the latest", () => {
    expect(getAttachmentVersionRef(attachment(), project)).toEqual({
      workspaceSlug: "ws",
      projectId: "p1",
      documentId: "d1",
      number: 3,
      isLatest: true,
    });
    expect(getAttachmentVersionRef(attachment({ source: "native" }), project)).toBeUndefined();
    expect(getAttachmentVersionRef(attachment({ document_id: null }), project)).toBeUndefined();
  });

  it("opens the version through the document store, not the attachment address", () => {
    const opened = attachmentToAnnotatedVersion(attachment(), project, "caption");
    expect(opened?.source.url).toContain("/api/workspaces/ws/projects/p1/documents/d1/versions/3/download/");
    expect(opened?.source.url).toContain("disposition=inline");
    expect(opened?.source.caption).toBe("caption");
    expect(attachmentToAnnotatedVersion(attachment({ source: "native" }), project)).toBeUndefined();
  });

  it("builds the breadcrumbs of a folder path from the library root", () => {
    expect(getBreadcrumbs("", "Documents")).toEqual([{ name: "Documents", path: "" }]);
    expect(getBreadcrumbs("A/B", "Documents")).toEqual([
      { name: "Documents", path: "" },
      { name: "A", path: "A" },
      { name: "B", path: "A/B" },
    ]);
  });

  it("recognises a SharePoint address early; the server decides for real", () => {
    expect(looksLikeSharePointAddress(" https://contoso.sharepoint.com/sites/x/file.pdf ")).toBe(true);
    expect(looksLikeSharePointAddress("http://contoso.sharepoint.com/x")).toBe(false);
    expect(looksLikeSharePointAddress("https://example.com/x")).toBe(false);
    expect(looksLikeSharePointAddress("not a url")).toBe(false);
  });

  it("says what went wrong in the person's language where the code is known", () => {
    expect(getSharePointAttachmentErrorMessage({ error_code: "outside_library", error: "x" }, "fallback", t)).toBe(
      "outside"
    );
    // a code without a translation falls back to the server's sentence, then to the fallback
    expect(getSharePointAttachmentErrorMessage({ error_code: "other", error: "server" }, "fallback", t)).toBe("server");
    expect(getSharePointAttachmentErrorMessage(undefined, "fallback", t)).toBe("fallback");
  });

  it("finishes an upload through the attachment endpoint of the work item", async () => {
    const service = {
      beginUpload: vi.fn().mockResolvedValue({ upload_token: "t" }),
      finishAttachment: vi.fn().mockResolvedValue({ id: "a1" }),
    };
    const api = createAttachmentUploadApi(service, "i1");
    await api.beginUpload("ws", "p1", { name: "a.pdf", type: "application/pdf", size: 1, issue_id: "i1" });
    expect(service.beginUpload).toHaveBeenCalledWith("ws", "p1", expect.objectContaining({ issue_id: "i1" }));
    await expect(api.finishUpload("ws", "p1", "token", "sha")).resolves.toEqual({ id: "a1" });
    expect(service.finishAttachment).toHaveBeenCalledWith("ws", "p1", "i1", "token", "sha");
  });
});
