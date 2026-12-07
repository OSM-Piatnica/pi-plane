/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import axios, { isAxiosError, isCancel } from "axios";
// plane imports
import { buildSignedUploadRequest } from "@plane/services";
import type {
  TDocumentUploadBegin,
  TDocumentUploadRequest,
  TDocumentUploadResult,
  TDocumentUploadTarget,
} from "@plane/types";
import { Sha256, sha256OfBlob } from "@plane/utils";

/**
 * Sends a file to the document store (B3, docs/document-store.md): begin the upload, send the bytes as the store asks,
 * finish with the SHA-256 the browser computed.
 *
 * - **Native store.** S3-compatible storage gets one multipart form POST, Azure Blob Storage one PUT. The file is
 *   hashed first, slice by slice, so even a large file is never held in memory whole.
 * - **SharePoint.** The API opens a Graph upload session and the browser PUTs the file to it in ranges
 *   (`Content-Range`) of the size the API names, hashing each range as it goes. Nothing is sent to Pi-Plane's own
 *   address for the bytes: the upload URL is pre-authenticated and carries no cookies or other credentials. Whether
 *   the browser may do this from Pi-Plane's origin is the CORS question B1 settles; until then the store may answer
 *   `kind: "proxy"`, which this uploader refuses with `upload_unsupported`.
 */

export type TDocumentUploadPhase = "hashing" | "uploading" | "finishing";

export type TDocumentUploadProgress = { phase: TDocumentUploadPhase; loaded: number; total: number };

/** What to upload: a new document of a work item, or a new version of a document. */
export type TDocumentUploadTargetRef = { documentId: string } | { issueId: string };

/**
 * The two document calls the uploader needs; `DocumentService` has them. `TResult` is what finishing answers: the
 * document with its version, or (B5) the work item attachment the upload was attached as.
 */
export type TDocumentUploadApi<TResult = TDocumentUploadResult> = {
  beginUpload: (
    workspaceSlug: string,
    projectId: string,
    data: TDocumentUploadRequest
  ) => Promise<TDocumentUploadBegin>;
  finishUpload: (workspaceSlug: string, projectId: string, uploadToken: string, sha256: string) => Promise<TResult>;
};

type TTransferOptions = {
  signal?: AbortSignal;
  onProgress?: (loaded: number) => void;
};

/** The requests that carry bytes to the storage, kept apart so a test can stand in for the network. */
export type TDocumentUploadHttp = {
  /** A form POST or a PUT of the whole file (the native store). */
  sendWhole: (target: TDocumentUploadTarget, file: File, options: TTransferOptions) => Promise<void>;
  /** One range of an upload session; resolves with the status the storage answered. */
  sendRange: (
    url: string,
    chunk: Blob,
    range: { start: number; end: number; total: number },
    options: TTransferOptions
  ) => Promise<number>;
};

/** The share of the bytes done, as a whole percent. */
export const getUploadPercent = (progress: TDocumentUploadProgress | undefined): number =>
  progress && progress.total > 0 ? Math.min(100, Math.floor((progress.loaded / progress.total) * 100)) : 0;

/** An error the uploader raises itself, in the shape of the API's errors. */
export type TDocumentUploadError = { error: string; error_code: string };

export const UPLOAD_UNSUPPORTED_CODE = "upload_unsupported";
export const UPLOAD_FAILED_CODE = "upload_failed";

// Graph wants every range but the last to be a multiple of 320 KiB; ten of them is a sensible default
const DEFAULT_CHUNK_MULTIPLE = 320 * 1024;
const DEFAULT_CHUNK_SIZE = DEFAULT_CHUNK_MULTIPLE * 32;
const RANGE_RETRIES = 2;

/** The size of the ranges of an upload session: the size the API names, cut down to a multiple of the unit. */
export const getRangeSize = (target: Pick<TDocumentUploadTarget, "chunk_size" | "chunk_multiple">): number => {
  const multiple = target.chunk_multiple && target.chunk_multiple > 0 ? target.chunk_multiple : DEFAULT_CHUNK_MULTIPLE;
  const wanted = target.chunk_size && target.chunk_size > 0 ? target.chunk_size : DEFAULT_CHUNK_SIZE;
  return Math.max(multiple, Math.floor(wanted / multiple) * multiple);
};

/** The `Content-Range` header of a range. `end` is the last byte of the range, inclusive. */
export const getContentRange = (range: { start: number; end: number; total: number }): string =>
  `bytes ${range.start}-${range.end}/${range.total}`;

const fail = (code: string, error: string): TDocumentUploadError => ({ error, error_code: code });

const defaultHttp: TDocumentUploadHttp = {
  sendWhole: async (target, file, options) => {
    // the storage address is signed: no cookies, and no headers of ours beyond what the store asked for
    const request = buildSignedUploadRequest(
      {
        asset_id: "",
        asset_url: "",
        upload_data: {
          url: target.url,
          fields: target.fields ?? {},
          method: target.kind === "put" ? "PUT" : "POST",
          headers: target.headers,
        },
      },
      file
    );
    await axios.request({
      method: request.method,
      url: request.url,
      data: request.data,
      headers: request.headers,
      withCredentials: false,
      signal: options.signal,
      onUploadProgress: (event) => options.onProgress?.(event.loaded),
    });
  },
  sendRange: async (url, chunk, range, options) => {
    const response = await axios.put(url, chunk, {
      headers: { "Content-Range": getContentRange(range), "Content-Type": "application/octet-stream" },
      withCredentials: false,
      signal: options.signal,
      // 202 is the answer to every range but the last
      validateStatus: (status) => status >= 200 && status < 300,
      onUploadProgress: (event) => options.onProgress?.(event.loaded),
    });
    return response.status;
  },
};

const isRetryable = (error: unknown): boolean => {
  if (isCancel(error)) return false;
  if (!isAxiosError(error)) return false;
  const status = error.response?.status;
  return status === undefined || status >= 500 || status === 429;
};

const sendRangeWithRetry = async (
  http: TDocumentUploadHttp,
  url: string,
  chunk: Blob,
  range: { start: number; end: number; total: number },
  options: TTransferOptions
): Promise<number> => {
  for (let attempt = 0; ; attempt++) {
    try {
      // oxlint-disable-next-line no-await-in-loop -- retries go one after the other
      return await http.sendRange(url, chunk, range, options);
    } catch (error) {
      if (attempt >= RANGE_RETRIES || !isRetryable(error)) throw error;
      // oxlint-disable-next-line no-await-in-loop -- ranges go in order
      await new Promise((resolve) => setTimeout(resolve, 500 * 2 ** attempt));
    }
  }
};

type TUploadOptions<TResult = TDocumentUploadResult> = {
  api: TDocumentUploadApi<TResult>;
  workspaceSlug: string;
  projectId: string;
  file: File;
  target: TDocumentUploadTargetRef;
  signal?: AbortSignal;
  onProgress?: (progress: TDocumentUploadProgress) => void;
  /** Stands in for the network in tests. */
  http?: TDocumentUploadHttp;
};

/** Uploads `file` as a new document of a work item, or as the next version of a document. */
export const uploadDocumentFile = async <TResult = TDocumentUploadResult>(
  options: TUploadOptions<TResult>
): Promise<TResult> => {
  const { api, workspaceSlug, projectId, file, target, signal, onProgress, http = defaultHttp } = options;
  if (file.size <= 0) throw fail("invalid_size", "The file is empty.");
  const type = file.type || "application/octet-stream";
  const request: TDocumentUploadRequest =
    "documentId" in target
      ? { document_id: target.documentId, type, size: file.size }
      : { name: file.name, type, size: file.size, issue_id: target.issueId };

  const begun = await api.beginUpload(workspaceSlug, projectId, request);
  const store = begun.upload;
  let sha256: string;

  try {
    if (store.kind === "upload_session") {
      sha256 = await sendInRanges(http, store, file, signal, onProgress);
    } else if (store.kind === "presigned_post" || store.kind === "put") {
      sha256 = await sha256OfBlob(file, {
        signal,
        onProgress: (loaded) => onProgress?.({ phase: "hashing", loaded, total: file.size }),
      });
      await http.sendWhole(store, file, {
        signal,
        onProgress: (loaded) =>
          onProgress?.({ phase: "uploading", loaded: Math.min(loaded, file.size), total: file.size }),
      });
    } else {
      throw fail(UPLOAD_UNSUPPORTED_CODE, "This storage cannot take uploads from the browser.");
    }
  } catch (error) {
    if (isCancel(error) || signal?.aborted) throw error;
    // the API's own errors and ours already have a code; anything else is a failed transfer
    if (error && typeof error === "object" && "error_code" in error) throw error;
    throw fail(UPLOAD_FAILED_CODE, "The file could not be sent to the storage.");
  }

  onProgress?.({ phase: "finishing", loaded: file.size, total: file.size });
  return api.finishUpload(workspaceSlug, projectId, begun.upload_token, sha256);
};

/** Sends a file to an upload session range by range, hashing each range as it goes. */
const sendInRanges = async (
  http: TDocumentUploadHttp,
  target: TDocumentUploadTarget,
  file: File,
  signal: AbortSignal | undefined,
  onProgress: TUploadOptions["onProgress"]
): Promise<string> => {
  const rangeSize = getRangeSize(target);
  const hash = new Sha256();
  for (let start = 0; start < file.size; start += rangeSize) {
    signal?.throwIfAborted();
    const end = Math.min(start + rangeSize, file.size) - 1;
    const chunk = file.slice(start, end + 1);
    // oxlint-disable-next-line no-await-in-loop -- ranges are read and sent in order
    hash.update(new Uint8Array(await chunk.arrayBuffer()));
    // oxlint-disable-next-line no-await-in-loop -- ranges are read and sent in order
    await sendRangeWithRetry(
      http,
      target.url,
      chunk,
      { start, end, total: file.size },
      {
        signal,
        onProgress: (loaded) =>
          onProgress?.({ phase: "uploading", loaded: Math.min(start + loaded, file.size), total: file.size }),
      }
    );
    onProgress?.({ phase: "uploading", loaded: end + 1, total: file.size });
  }
  return hash.digestHex();
};
