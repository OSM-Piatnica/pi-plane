/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { once } from "node:events";
import type { Server } from "node:http";
import { HocuspocusProvider } from "@hocuspocus/provider";
import { Hocuspocus } from "@hocuspocus/server";
import express from "express";
import expressWs from "express-ws";
import type { Request } from "express";
import * as Y from "yjs";
import { describe, expect, it, vi } from "vitest";
import { CollaborationController } from "@/controllers/collaboration.controller";
import { WS_MAX_PAYLOAD_BYTES } from "@/lib/unauthenticated-socket-guard";

// What the editor relies on to stop resending an edit that can never arrive (use-yjs-setup.ts).
describe("an edit over the websocket limit", () => {
  it("closes the socket with 1009, and a client that stops then does not reconnect", async () => {
    const hocuspocus = new Hocuspocus({ quiet: true });
    const controller = new CollaborationController(hocuspocus);
    const { app } = expressWs(express(), undefined, { wsOptions: { maxPayload: WS_MAX_PAYLOAD_BYTES } });
    app.ws("/", (ws, req) => controller.handleConnection(ws as never, req as Request));
    const http: Server = app.listen(0);
    await once(http, "listening");

    const codes: number[] = [];
    let connections = 0;
    const document = new Y.Doc();
    const provider = new HocuspocusProvider({
      url: `ws://127.0.0.1:${(http.address() as { port: number }).port}/`,
      name: "page-1",
      document,
      token: "test-token",
      onConnect: () => {
        connections += 1;
      },
    });
    // "disconnect", not "close": the provider has already scheduled its reconnect by the time "close" is emitted
    provider.on("disconnect", ({ event }: { event: { code: number } }) => {
      codes.push(event.code);
      provider.configuration.websocketProvider.shouldConnect = false;
    });

    try {
      await vi.waitFor(() => expect(provider.isSynced).toBe(true), { timeout: 10_000 });

      const connectionsBefore = connections;
      document.getText("t").insert(0, "a".repeat(WS_MAX_PAYLOAD_BYTES + 1));

      await vi.waitFor(() => expect(codes).not.toHaveLength(0), { timeout: 10_000 });
      // the provider reconnects after about a second unless it was stopped
      await new Promise((resolve) => setTimeout(resolve, 2500));
      expect(codes).toEqual([1009]);
      expect(connections).toBe(connectionsBefore);
    } finally {
      provider.destroy();
      document.destroy();
      http.closeAllConnections();
      http.close();
    }
  }, 30_000);
});
