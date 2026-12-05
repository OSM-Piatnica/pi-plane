/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { createHash } from "node:crypto";
import { describe, expect, it, vi } from "vitest";
import type { TDocumentUploadBegin, TDocumentUploadResult, TDocumentUploadTarget } from "@plane/types";
import type { TDocumentUploadApi, TDocumentUploadHttp } from "../../helpers/document-upload";
import { getContentRange, getRangeSize, getUploadPercent, uploadDocumentFile } from "../../helpers/document-upload";

const KIB = 1024;
const sha = (bytes: Uint8Array) => createHash("sha256").update(bytes).digest("hex");
const bytesOf = (length: number) => Uint8Array.from({ length }, (_, index) => (index * 7 + 3) & 0xff);
const fileOf = (bytes: Uint8Array, name = "Label.pdf") => new File([bytes], name, { type: "application/pdf" });

const makeApi = (upload: TDocumentUploadTarget) => {
  const finished = { id: "doc", version: { id: "dv1" } } as unknown as TDocumentUploadResult;
  const api = {
    beginUpload: vi.fn(
      async (): Promise<TDocumentUploadBegin> => ({ upload_id: "u", upload_token: "token", provider: "native", upload })
    ),
    finishUpload: vi.fn(async () => finished),
  } satisfies TDocumentUploadApi;
  return { api, finished };
};

describe("range helpers", () => {
  it("cuts the range size to a multiple of the unit the store names", () => {
    expect(getRangeSize({ chunk_size: 10 * 1024 * KIB, chunk_multiple: 320 * KIB })).toBe(32 * 320 * KIB);
    expect(getRangeSize({ chunk_size: 100, chunk_multiple: 320 * KIB })).toBe(320 * KIB);
    expect(getRangeSize({})).toBeGreaterThan(0);
  });

  it("writes Content-Range with an inclusive end", () => {
    expect(getContentRange({ start: 0, end: 99, total: 250 })).toBe("bytes 0-99/250");
  });

  it("reports the share done as a whole percent", () => {
    expect(getUploadPercent({ phase: "uploading", loaded: 1, total: 3 })).toBe(33);
    expect(getUploadPercent({ phase: "uploading", loaded: 5, total: 3 })).toBe(100);
    expect(getUploadPercent(undefined)).toBe(0);
  });
});

describe("uploadDocumentFile", () => {
  it("sends a whole file to the native store and finishes with its SHA-256", async () => {
    const bytes = bytesOf(5000);
    const { api, finished } = makeApi({ kind: "presigned_post", url: "https://s3.test/bucket", fields: { key: "k" } });
    const sendWhole = vi.fn(async () => undefined);
    const http: TDocumentUploadHttp = { sendWhole, sendRange: vi.fn() };

    const result = await uploadDocumentFile({
      api,
      http,
      workspaceSlug: "w",
      projectId: "p",
      file: fileOf(bytes),
      target: { issueId: "i1" },
    });

    expect(result).toBe(finished);
    expect(api.beginUpload).toHaveBeenCalledWith("w", "p", {
      name: "Label.pdf",
      type: "application/pdf",
      size: 5000,
      issue_id: "i1",
    });
    expect(sendWhole).toHaveBeenCalledTimes(1);
    expect(api.finishUpload).toHaveBeenCalledWith("w", "p", "token", sha(bytes));
  });

  it("asks for a new version of a document by its ID", async () => {
    const { api } = makeApi({ kind: "put", url: "https://blob.test/x", headers: { "x-ms-blob-type": "BlockBlob" } });
    await uploadDocumentFile({
      api,
      http: { sendWhole: vi.fn(async () => undefined), sendRange: vi.fn() },
      workspaceSlug: "w",
      projectId: "p",
      file: fileOf(bytesOf(10)),
      target: { documentId: "d1" },
    });
    expect(api.beginUpload).toHaveBeenCalledWith("w", "p", { document_id: "d1", type: "application/pdf", size: 10 });
  });

  it("sends a SharePoint upload session in ranges and hashes them as it goes", async () => {
    const unit = 320 * KIB;
    const bytes = bytesOf(2 * unit + 123);
    const { api } = makeApi({
      kind: "upload_session",
      url: "https://x.sharepoint.com/s",
      chunk_size: unit,
      chunk_multiple: unit,
    });
    const ranges: string[] = [];
    const sendRange = vi.fn(async (_url: string, chunk: Blob, range: { start: number; end: number; total: number }) => {
      ranges.push(getContentRange(range));
      expect(chunk.size).toBe(range.end - range.start + 1);
      return range.end + 1 === range.total ? 201 : 202;
    });

    await uploadDocumentFile({
      api,
      http: { sendWhole: vi.fn(), sendRange },
      workspaceSlug: "w",
      projectId: "p",
      file: fileOf(bytes),
      target: { documentId: "d1" },
    });

    const total = bytes.length;
    expect(ranges).toEqual([
      `bytes 0-${unit - 1}/${total}`,
      `bytes ${unit}-${2 * unit - 1}/${total}`,
      `bytes ${2 * unit}-${total - 1}/${total}`,
    ]);
    expect(api.finishUpload).toHaveBeenCalledWith("w", "p", "token", sha(bytes));
  });

  it("refuses a store that wants the bytes sent through the API", async () => {
    const { api } = makeApi({ kind: "proxy", url: "" });
    await expect(
      uploadDocumentFile({
        api,
        http: { sendWhole: vi.fn(), sendRange: vi.fn() },
        workspaceSlug: "w",
        projectId: "p",
        file: fileOf(bytesOf(10)),
        target: { documentId: "d1" },
      })
    ).rejects.toMatchObject({ error_code: "upload_unsupported" });
    expect(api.finishUpload).not.toHaveBeenCalled();
  });

  it("calls a failed transfer upload_failed and does not finish", async () => {
    const { api } = makeApi({ kind: "presigned_post", url: "https://s3.test/b", fields: {} });
    const http: TDocumentUploadHttp = {
      sendWhole: vi.fn(async () => {
        throw new Error("network");
      }),
      sendRange: vi.fn(),
    };
    await expect(
      uploadDocumentFile({
        api,
        http,
        workspaceSlug: "w",
        projectId: "p",
        file: fileOf(bytesOf(10)),
        target: { documentId: "d1" },
      })
    ).rejects.toMatchObject({ error_code: "upload_failed" });
    expect(api.finishUpload).not.toHaveBeenCalled();
  });

  it("refuses an empty file before asking the API anything", async () => {
    const { api } = makeApi({ kind: "put", url: "u" });
    await expect(
      uploadDocumentFile({
        api,
        workspaceSlug: "w",
        projectId: "p",
        file: fileOf(new Uint8Array()),
        target: { documentId: "d1" },
      })
    ).rejects.toMatchObject({ error_code: "invalid_size" });
    expect(api.beginUpload).not.toHaveBeenCalled();
  });

  it("passes the API's own refusal through", async () => {
    const { api } = makeApi({ kind: "put", url: "u" });
    api.beginUpload.mockRejectedValueOnce({ error: "taken", error_code: "name_taken" });
    await expect(
      uploadDocumentFile({
        api,
        workspaceSlug: "w",
        projectId: "p",
        file: fileOf(bytesOf(4)),
        target: { issueId: "i" },
      })
    ).rejects.toMatchObject({ error_code: "name_taken" });
  });
});
