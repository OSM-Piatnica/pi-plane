/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

// Documents of the document store, as `.../projects/<id>/documents/` answers them. See `docs/document-store.md`.

import type { TDocumentProvider } from "./document-library";

export type TDocumentChecksumStatus = "pending" | "verified" | "mismatch";

export type TDocumentVersion = {
  id: string;
  document: string;
  number: number;
  mime_type: string;
  size: number;
  sha256: string;
  checksum_status: TDocumentChecksumStatus;
  checksum_checked_at: string | null;
  source: string;
  uploaded_by: string | null;
  uploaded_at: string | null;
};

export type TDocument = {
  id: string;
  workspace: string;
  project: string;
  issue: string | null;
  name: string;
  mime_type: string;
  provider: TDocumentProvider;
  web_url: string;
  created_by: string | null;
  created_at: string;
  latest_version: TDocumentVersion | null;
  version_count: number;
};

export type TDocumentDetail = TDocument & { versions: TDocumentVersion[]; changed_externally: boolean | null };

/**
 * What the browser does with the bytes: a form POST (`presigned_post`, S3), one PUT (`put`, Azure), ranges of a PUT
 * (`upload_session`, SharePoint). `proxy` is reserved and not used yet.
 */
export type TDocumentUploadTarget = {
  kind: "presigned_post" | "put" | "upload_session" | "proxy";
  url: string;
  method?: string;
  fields?: Record<string, string>;
  headers?: Record<string, string>;
  expires_at?: string;
  /** upload_session: the largest range, and the unit every range but the last must be a multiple of. */
  chunk_size?: number;
  chunk_multiple?: number;
};

export type TDocumentUploadBegin = {
  upload_id: string;
  upload_token: string;
  provider: TDocumentProvider;
  upload: TDocumentUploadTarget;
};

/** The document the upload finished, with the version it recorded. */
export type TDocumentUploadResult = TDocument & { version: TDocumentVersion };

/** A new document, or a new version of `document_id`. */
export type TDocumentUploadRequest =
  | { name: string; type: string; size: number; issue_id?: string }
  | { document_id: string; type: string; size: number; replace_external_change?: boolean };
