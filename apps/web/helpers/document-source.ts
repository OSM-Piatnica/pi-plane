/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { API_BASE_URL } from "@plane/constants";
import type { TDocumentVersionRef } from "@plane/types";
import type { TDocumentSource } from "@/components/document-viewer";

type TVersionAddress = Pick<TDocumentVersionRef, "workspaceSlug" | "projectId" | "documentId" | "number">;

/**
 * The address of the bytes of one version of a document. The API checks access and redirects to the storage;
 * `inline` asks for the file to be shown rather than saved (honoured by the native store for the types that are safe
 * inline).
 */
export const getDocumentVersionUrl = (version: TVersionAddress, disposition: "inline" | "attachment"): string => {
  const { workspaceSlug, projectId, documentId, number } = version;
  const path = `/api/workspaces/${workspaceSlug}/projects/${projectId}/documents/${documentId}/versions/${number}/download/`;
  return `${API_BASE_URL}${path}${disposition === "inline" ? "?disposition=inline" : ""}`;
};

type TVersionSourceInput = {
  version: TVersionAddress;
  name: string;
  mimeType: string;
  caption?: string;
};

/** What the viewer needs to open one version of a document of the store: where its bytes are, and what they are. */
export const getDocumentVersionSource = (input: TVersionSourceInput): TDocumentSource => {
  const { version, name, mimeType, caption } = input;
  return {
    id: `${version.documentId}:${version.number}`,
    name,
    mimeType,
    url: getDocumentVersionUrl(version, "inline"),
    downloadUrl: getDocumentVersionUrl(version, "attachment"),
    caption,
  };
};
