/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { EventEmitter } from "node:events";
import { Hocuspocus } from "@hocuspocus/server";
import { afterEach, describe, expect, it, vi } from "vitest";
import { Redis } from "@/extensions/redis";
import { AdminCommand, CloseCode, ForceCloseReason } from "@/types/admin-commands";

// Redis pub/sub in memory. As with ioredis, a connection gets each message of its channels both as a string and as a
// buffer, whichever of its users subscribed to the channel.
const connections: FakeRedis[] = [];
const redisState = vi.hoisted(() => ({ client: null as unknown }));
vi.mock("@/redis", () => ({ redisManager: { getClient: () => redisState.client } }));

class FakeRedis extends EventEmitter {
  status = "ready";
  options = { db: 0 };
  channels = new Set<string>();

  constructor() {
    super();
    connections.push(this);
  }

  duplicate() {
    return new FakeRedis();
  }

  subscribe(channel: string) {
    this.channels.add(channel);
    return Promise.resolve(1);
  }

  unsubscribe(channel: string) {
    this.channels.delete(channel);
    return Promise.resolve(1);
  }

  publish(channel: string, message: string) {
    const receivers = connections.filter((client) => client.channels.has(channel));
    for (const client of receivers) {
      client.emit("messageBuffer", Buffer.from(channel), Buffer.from(message));
      client.emit("message", channel, message);
    }
    return Promise.resolve(receivers.length);
  }

  quit() {
    return Promise.resolve("OK");
  }

  disconnect() {
    this.channels.clear();
  }
}

describe("admin commands over Redis", () => {
  const rejections: unknown[] = [];
  const onRejection = (reason: unknown) => rejections.push(reason);

  afterEach(() => {
    process.off("unhandledRejection", onRejection);
  });

  it("reach the handler and are not read as a document message", async () => {
    process.on("unhandledRejection", onRejection);
    redisState.client = new FakeRedis();
    const redis = new Redis();
    await redis.onConfigure({ instance: new Hocuspocus({ quiet: true }) } as never);
    const received = vi.fn();
    redis.onAdminCommand(AdminCommand.FORCE_CLOSE, received);

    const command = {
      command: AdminCommand.FORCE_CLOSE,
      docId: "page-1",
      reason: ForceCloseReason.DOCUMENT_TOO_LARGE,
      code: CloseCode.DOCUMENT_TOO_LARGE,
      originServer: "unknown",
      timestamp: "2026-01-01T00:00:00.000Z",
    } as const;
    await redis.publishAdminCommand(command);
    // Node reports an unhandled rejection only after the microtask queue has drained.
    await new Promise((resolve) => setTimeout(resolve, 10));

    expect(received).toHaveBeenCalledExactlyOnceWith(command);
    expect(rejections).toEqual([]);
    await redis.onDestroy();
  });
});
