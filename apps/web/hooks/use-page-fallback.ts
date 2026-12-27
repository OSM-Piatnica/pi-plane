/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * Modified by Okręgowa Spółdzielnia Mleczarska w Piątnicy in 2026.
 * See the LICENSE file for details.
 */

import { useCallback, useEffect, useRef, useState } from "react";
import type { EditorRefApi, CollaborationState } from "@plane/editor";
// plane editor
import { convertBinaryDataToBase64String, getBinaryDataFromDocumentEditorHTMLString } from "@plane/editor";
// plane types
import type { TDocumentPayload } from "@plane/types";
// hooks
import useAutoSave from "@/hooks/use-auto-save";
import type { TPageInstance } from "@/store/pages/base-page";

type TArgs = {
  editorRef: React.RefObject<EditorRefApi | null>;
  fetchPageDescription: () => Promise<ArrayBuffer>;
  collaborationState: CollaborationState | null;
  updatePageDescription: (data: TDocumentPayload) => Promise<void>;
  page: TPageInstance;
  /** Told whether the API refuses the page as too large. The live server cannot report that while disconnected. */
  onTooLargeChange: (pageId: string, isTooLarge: boolean) => void;
};

export const usePageFallback = (args: TArgs) => {
  const { editorRef, fetchPageDescription, collaborationState, updatePageDescription, page, onTooLargeChange } = args;
  const hasShownFallbackToast = useRef(false);
  const isSavingRef = useRef(false);
  // The last save the API refused as too large: sending that much again cannot succeed.
  const refusedSaveRef = useRef<{ pageId: string | undefined; size: number } | null>(null);

  const [isFetchingFallbackBinary, setIsFetchingFallbackBinary] = useState(false);

  // Derive connection failure from collaboration state
  const hasConnectionFailed = collaborationState?.stage.kind === "disconnected";

  const handleUpdateDescription = useCallback(async () => {
    if (!hasConnectionFailed || isSavingRef.current) return;
    const editor = editorRef.current;
    if (!editor) return;

    // Show toast notification when fallback mechanism kicks in (only once)
    if (!hasShownFallbackToast.current) {
      console.warn("Websocket Connection lost, your changes are being saved using backup mechanism.");
      hasShownFallbackToast.current = true;
    }

    try {
      isSavingRef.current = true;
      setIsFetchingFallbackBinary(true);

      const latestEncodedDescription = await fetchPageDescription();
      let latestDecodedDescription: Uint8Array;
      if (latestEncodedDescription && latestEncodedDescription.byteLength > 0) {
        latestDecodedDescription = new Uint8Array(latestEncodedDescription);
      } else {
        const pageDescriptionHtml = page.description_html;
        latestDecodedDescription = getBinaryDataFromDocumentEditorHTMLString(
          pageDescriptionHtml ?? "<p></p>",
          page.name
        );
      }

      editor.setProviderDocument(latestDecodedDescription);
      const { binary, html, json } = editor.getDocument();
      if (!binary || !json) return;
      const encodedBinary = convertBinaryDataToBase64String(binary);

      const size = encodedBinary.length + html.length + JSON.stringify(json).length;
      const refused = refusedSaveRef.current;
      if (refused && refused.pageId === page.id && size >= refused.size) {
        // Reported again: the user may have been on another page since.
        if (page.id) onTooLargeChange(page.id, true);
        return;
      }

      try {
        await updatePageDescription({
          description_binary: encodedBinary,
          description_html: html,
          description_json: json,
        });
      } catch (error: any) {
        if (error?.response?.status === 413) {
          refusedSaveRef.current = { pageId: page.id, size };
          if (page.id) onTooLargeChange(page.id, true);
        }
        throw error;
      }
      if (page.id) onTooLargeChange(page.id, false);
    } catch (error: any) {
      console.error(error);
    } finally {
      isSavingRef.current = false;
      setIsFetchingFallbackBinary(false);
    }
  }, [
    editorRef,
    fetchPageDescription,
    hasConnectionFailed,
    updatePageDescription,
    page.id,
    page.description_html,
    page.name,
    onTooLargeChange,
  ]);

  // Save once when the connection fails; after that only the autosave retries. Depending on the callback itself would
  // loop: a failed save changes page.description_html and back, which gives a new callback each time.
  const saveRef = useRef(handleUpdateDescription);
  useEffect(() => {
    saveRef.current = handleUpdateDescription;
  }, [handleUpdateDescription]);

  useEffect(() => {
    if (hasConnectionFailed) {
      saveRef.current();
    } else {
      // Reset toast flag when connection is restored
      hasShownFallbackToast.current = false;
    }
  }, [hasConnectionFailed]);

  useAutoSave(handleUpdateDescription);

  return { isFetchingFallbackBinary };
};
