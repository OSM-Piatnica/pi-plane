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
  | { name: string; type: string; size: number; issue_id?: string; provider?: "sharepoint" }
  | { document_id: string; type: string; size: number; replace_external_change?: boolean };

// SharePoint files as work item attachments (B5), as `.../issues/<id>/document-attachments/` answers them.

/** Whether the SharePoint actions are offered for a work item, and where the files go. */
export type TDocumentAttachmentTarget = {
  available: boolean;
  /** "" when available; else "sharepoint_off", "no_library" or "chosen". */
  reason: "" | "sharepoint_off" | "no_library" | "chosen";
  message: string;
  library: { id: string; name: string; web_url: string; folder_web_url: string; has_address: boolean } | null;
  max_file_size: number | null;
};

/** A folder or file of the project's library. `path` is from the library's root folder. */
export type TDocumentBrowseEntry = {
  name: string;
  path: string;
  is_folder: boolean;
  web_url: string;
  size?: number;
  mime_type?: string;
  /** Files only: a name and a type that attachments take, not empty. */
  linkable?: boolean;
};

export type TDocumentBrowse = {
  path: string;
  library: NonNullable<TDocumentAttachmentTarget["library"]>;
  entries: TDocumentBrowseEntry[];
};

/** A file already in the library, by its path or by the address SharePoint shows for it. */
export type TDocumentAttachmentLink = { path: string } | { url: string };
