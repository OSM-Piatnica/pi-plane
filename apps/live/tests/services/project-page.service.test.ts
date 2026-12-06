/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { describe, expect, it, vi } from "vitest";

const PAGE_ID = "11111111-1111-4111-8111-111111111111";
const PROJECT_ID = "22222222-2222-4222-8222-222222222222";

vi.mock("@plane/logger", () => ({ logger: { info: vi.fn(), error: vi.fn(), warn: vi.fn(), debug: vi.fn() } }));

// the real APIService pulls in unbuilt workspace packages; only its verbs and headers matter here
vi.mock("@/services/api.service", () => ({
  APIService: class {
    private headers: Record<string, string> = {};
    get = vi.fn().mockResolvedValue({ data: {} });
    patch = vi.fn().mockResolvedValue({ data: {} });
    setHeader(key: string, value: string) {
      this.headers[key] = value;
    }
    getHeader() {
      return this.headers;
    }
  },
}));

import { ProjectPageService } from "@/services/page/project-page.service";

const build = (projectId: string | null) =>
  new ProjectPageService({ workspaceSlug: "my.ws", projectId, cookie: "session=abc" });

describe("ProjectPageService", () => {
  it("talks to the project endpoints for a project page", async () => {
    const service = build(PROJECT_ID);
    await service.fetchDetails(PAGE_ID);
    expect(service.get).toHaveBeenCalledWith(
      `/api/workspaces/my.ws/projects/${PROJECT_ID}/pages/${PAGE_ID}/`,
      expect.anything()
    );
  });

  it("talks to the wiki endpoints for a page without a project", async () => {
    const service = build(null);
    await service.fetchDetails(PAGE_ID);
    expect(service.get).toHaveBeenCalledWith(`/api/workspaces/my.ws/wiki/pages/${PAGE_ID}/`, expect.anything());
    await service.updatePageProperties(PAGE_ID, { data: { name: "New" } });
    expect(service.patch).toHaveBeenCalledWith(
      `/api/workspaces/my.ws/wiki/pages/${PAGE_ID}/`,
      { name: "New" },
      expect.anything()
    );
  });

  it("still needs a workspace and a cookie", () => {
    expect(() => new ProjectPageService({ workspaceSlug: null, projectId: null, cookie: "c" })).toThrow();
    expect(() => new ProjectPageService({ workspaceSlug: "ws", projectId: null, cookie: null })).toThrow();
  });
});
