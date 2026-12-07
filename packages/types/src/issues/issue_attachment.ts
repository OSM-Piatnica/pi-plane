/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * Modified by Okręgowa Spółdzielnia Mleczarska w Piątnicy in 2026.
 * See the LICENSE file for details.
 */

import type { TFileSignedURLResponse } from "../file";

export type TIssueAttachment = {
  id: string;
  attributes: {
    name: string;
    size: number;
    /** Mime type declared at upload (checked against ATTACHMENT_MIME_TYPES by the API). */
    type?: string;
  };
  asset_url: string;
  /**
   * Where the file is kept: Pi-Plane's own storage (`native`, also what answers without the field mean) or a
   * document of the store in a SharePoint library attached to the work item (`sharepoint`, B5).
   */
  source?: "native" | "sharepoint";
  /** SharePoint attachments: the document, its latest version, the file's address in SharePoint and the checksum. */
  document_id?: string | null;
  document_version?: number | null;
  web_url?: string;
  checksum_status?: "pending" | "verified" | "mismatch" | null;
  issue_id: string;
  // required
  updated_at: string;
  updated_by: string;
  created_by: string;
};

export type TIssueAttachmentUploadResponse = TFileSignedURLResponse & {
  attachment: TIssueAttachment;
};

export type TIssueAttachmentMap = {
  [issue_id: string]: TIssueAttachment;
};

export type TIssueAttachmentIdMap = {
  [issue_id: string]: string[];
};
