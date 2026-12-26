/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { HocuspocusProvider } from "@hocuspocus/provider";
import { useEffect, useRef } from "react";
// types
import type { BroadcastedEvent, ICollaborativeDocumentEditorProps } from "@/types";

const parseErrorEvent = (payload: string): BroadcastedEvent<"error"> | null => {
  try {
    const message = JSON.parse(payload) as Partial<BroadcastedEvent<"error">> | null;
    if (message?.action !== "error" || !message.data || !message.affectedPages) return null;
    return message as BroadcastedEvent<"error">;
  } catch {
    // Page actions are plain strings, not JSON.
    return null;
  }
};

/**
 * Hands the live server's error events (a page that could not be loaded or saved) to the app.
 */
export const useServerErrorEvents = (
  provider: HocuspocusProvider,
  updatePageProperties: ICollaborativeDocumentEditorProps["updatePageProperties"]
) => {
  // The callback changes on most renders; the listener must not be re-attached each time, or an event can be missed.
  const updatePagePropertiesRef = useRef(updatePageProperties);
  useEffect(() => {
    updatePagePropertiesRef.current = updatePageProperties;
  });

  useEffect(() => {
    const handleStateless = ({ payload }: { payload: string }) => {
      const event = parseErrorEvent(payload);
      if (event) updatePagePropertiesRef.current?.(event.affectedPages.currentPage, "error", event.data);
    };

    provider.on("stateless", handleStateless);
    return () => {
      provider.off("stateless", handleStateless);
    };
  }, [provider]);
};
