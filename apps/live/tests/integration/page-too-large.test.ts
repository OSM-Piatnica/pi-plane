/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { once } from "node:events";
import { HocuspocusProvider } from "@hocuspocus/provider";
import { Hocuspocus } from "@hocuspocus/server";
import type { Document } from "@hocuspocus/server";
import { AxiosError } from "axios";
import type { AxiosResponse } from "axios";
import { WebSocketServer } from "ws";
import * as Y from "yjs";
import { afterAll, beforeAll, describe, expect, it, vi } from "vitest";
import { Database } from "@/extensions/database";

// Redis only carries the broadcast back to the servers that hold the document; this delivers it directly.
const redis = vi.hoisted(() => ({ document: (_name: string): Document | undefined => undefined }));
vi.mock("@/extensions/redis", () => ({
  Redis: class {
    broadcastToDocument(name: string, payload: unknown) {
      redis.document(name)?.broadcastStateless(JSON.stringify(payload));
      return Promise.resolve(1);
    }
    publishAdminCommand() {
      return Promise.resolve(0);
    }
  },
}));

// The API accepts the page on load and answers every save with 413.
vi.mock("@/services/page/handler", () => ({
  getPageService: () => ({
    fetchDescriptionBinary: () => Promise.resolve(new Uint8Array()),
    fetchDetails: () => Promise.resolve({ name: "Page", description_html: "<p>Start</p>" }),
    updateDescriptionBinary: () =>
      Promise.reject(
        new AxiosError("Request failed with status code 413", "ERR_BAD_REQUEST", undefined, undefined, {
          status: 413,
          data: {},
        } as AxiosResponse)
      ),
  }),
}));

const { Redis } = await import("@/extensions/redis");

describe("saving a page the API finds too large", () => {
  const server = new Hocuspocus({
    quiet: true,
    onAuthenticate: () => Promise.resolve({ documentType: "project_page", userId: "u", workspaceSlug: "w" }),
    debounce: 20,
    maxDebounce: 100,
    extensions: [new Redis(), new Database()],
  });
  let socket: WebSocketServer;
  redis.document = (name) => server.documents.get(name);

  beforeAll(async () => {
    socket = new WebSocketServer({ host: "127.0.0.1", port: 0 });
    socket.on("connection", (ws, request) => server.handleConnection(ws, request));
    await once(socket, "listening");
  });

  afterAll(async () => {
    for (const client of socket.clients) client.terminate();
    await new Promise<void>((resolve) => socket.close(() => resolve()));
  });

  it("tells the editor why, then closes the document for it", async () => {
    const received: string[] = [];
    const document = new Y.Doc();
    const provider = new HocuspocusProvider({
      url: `ws://127.0.0.1:${(socket.address() as { port: number }).port}`,
      name: "page-1",
      document,
      token: "test-token",
      onStateless: ({ payload }) => received.push(JSON.parse(payload).action ?? JSON.parse(payload).type),
      onClose: () => received.push("close"),
    });
    try {
      await vi.waitFor(() => expect(provider.isSynced).toBe(true), { timeout: 10_000 });

      document.getXmlFragment("default").insert(0, [new Y.XmlElement("paragraph")]);

      await vi.waitFor(() => expect(received).toEqual(["error", "force_close", "close"]), { timeout: 10_000 });
    } finally {
      provider.destroy();
      document.destroy();
    }
  });
});
