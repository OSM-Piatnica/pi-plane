/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { EventEmitter } from "node:events";
import type { HocuspocusProvider } from "@hocuspocus/provider";
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import type { Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { createRealtimeEvent } from "@/types/document-collaborative-events";
import { useServerErrorEvents } from "../use-server-error-events";

const data = { error_message: "Too large", error_type: "store", error_code: "content_too_large" } as const;
// The payload the live server's broadcastError sends.
const payload = JSON.stringify(
  createRealtimeEvent({
    action: "error",
    page_id: "page-1",
    descendants_ids: [],
    data,
    workspace_slug: "acme",
    user_id: "user-1",
  })
);

let root: Root;
const provider = new EventEmitter();
const updatePageProperties = vi.fn();

function Harness({ callback }: { callback: typeof updatePageProperties }) {
  useServerErrorEvents(provider as unknown as HocuspocusProvider, callback);
  return null;
}

beforeEach(async () => {
  Reflect.set(globalThis, "IS_REACT_ACT_ENVIRONMENT", true);
  updatePageProperties.mockClear();
  root = createRoot(document.createElement("div"));
  await act(() => root.render(createElement(Harness, { callback: updatePageProperties })));
});

afterEach(async () => {
  await act(() => root.unmount());
  Reflect.deleteProperty(globalThis, "IS_REACT_ACT_ENVIRONMENT");
});

describe("server error events", () => {
  it("hands the live server's error to the app", () => {
    provider.emit("stateless", { payload });

    expect(updatePageProperties).toHaveBeenCalledExactlyOnceWith("page-1", "error", data);
  });

  it.each(["locked", "null", '{"type":"force_close"}', '{"action":"property_updated","data":{}}'])(
    "ignores another stateless message: %s",
    (other) => {
      provider.emit("stateless", { payload: other });

      expect(updatePageProperties).not.toHaveBeenCalled();
    }
  );

  it("calls the latest callback without attaching a second listener", async () => {
    const next = vi.fn();
    await act(() => root.render(createElement(Harness, { callback: next })));
    provider.emit("stateless", { payload });

    expect(provider.listenerCount("stateless")).toBe(1);
    expect(next).toHaveBeenCalledOnce();
    expect(updatePageProperties).not.toHaveBeenCalled();
  });

  it("stops listening when the editor closes", async () => {
    await act(() => root.render(null));

    expect(provider.listenerCount("stateless")).toBe(0);
  });
});
