// @vitest-environment happy-dom
/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { act, useState } from "react";
import { createRoot } from "react-dom/client";
import type { Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { TDocumentPayload } from "@plane/types";

vi.mock("@plane/editor", () => ({
  convertBinaryDataToBase64String: () => "binary",
  getBinaryDataFromDocumentEditorHTMLString: () => new Uint8Array(),
}));

const { usePageFallback } = await import("../../hooks/use-page-fallback");

const AUTO_SAVE_TIME = 30_000;
const api = vi.fn<(document: TDocumentPayload) => Promise<void>>();
let content = "";
const onTooLargeChange = vi.fn<(pageId: string, isTooLarge: boolean) => void>();

const editorRef = {
  current: {
    setProviderDocument: vi.fn(),
    getDocument: () => ({ binary: new Uint8Array([1]), html: content, json: {} }),
  },
};

function Harness() {
  const [html, setHtml] = useState("<p>saved</p>");
  usePageFallback({
    editorRef,
    onTooLargeChange,
    fetchPageDescription: () => Promise.resolve(new Uint8Array([1]).buffer),
    collaborationState: {
      stage: { kind: "disconnected", error: { type: "forced-close", code: 4001, message: "" } },
      isServerSynced: false,
      isServerDisconnected: true,
    },
    // as the page store does: show the new description at once, and put the old one back if the save fails
    updatePageDescription: async (document: TDocumentPayload) => {
      setHtml(document.description_html);
      try {
        await api(document);
      } catch (error) {
        setHtml(html);
        throw error;
      }
    },
    page: { id: "page-1", name: "Page", description_html: html },
  } as unknown as Parameters<typeof usePageFallback>[0]);
  return null;
}

const refusal = (status: number) => Object.assign(new Error("refused"), { response: { status } });

let root: Root;

const mount = () => act(() => root.render(<Harness />));
const waitForAutoSave = () => act(() => vi.advanceTimersByTimeAsync(AUTO_SAVE_TIME));

beforeEach(() => {
  Reflect.set(globalThis, "IS_REACT_ACT_ENVIRONMENT", true);
  vi.useFakeTimers();
  vi.spyOn(console, "error").mockImplementation(() => undefined);
  vi.spyOn(console, "warn").mockImplementation(() => undefined);
  api.mockReset();
  onTooLargeChange.mockReset();
  content = "<p>a very large page</p>";
  root = createRoot(document.createElement("div"));
});

afterEach(async () => {
  await act(() => root.unmount());
  vi.useRealTimers();
  vi.restoreAllMocks();
  Reflect.deleteProperty(globalThis, "IS_REACT_ACT_ENVIRONMENT");
});

describe("the backup save while disconnected", () => {
  it("does not send a page again after the API refused it as too large", async () => {
    api.mockRejectedValue(refusal(413));

    await mount();
    await waitForAutoSave();
    await waitForAutoSave();

    expect(api).toHaveBeenCalledOnce();
    // also reported on the attempts that are not sent
    expect(onTooLargeChange.mock.calls).toEqual(Array(3).fill(["page-1", true]));
  });

  it("saves once the page has become smaller", async () => {
    api.mockRejectedValueOnce(refusal(413)).mockResolvedValue();
    await mount();

    content = "<p>less</p>";
    await waitForAutoSave();

    expect(api).toHaveBeenCalledTimes(2);
    expect(api).toHaveBeenLastCalledWith(expect.objectContaining({ description_html: "<p>less</p>" }));
    expect(onTooLargeChange).toHaveBeenLastCalledWith("page-1", false);
  });

  it("retries another failure only on the autosave interval", async () => {
    api.mockRejectedValue(refusal(500));

    await mount();
    expect(api).toHaveBeenCalledOnce();
    await waitForAutoSave();

    expect(api).toHaveBeenCalledTimes(2);
    expect(onTooLargeChange).not.toHaveBeenCalled();
  });
});
