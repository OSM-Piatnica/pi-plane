/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { beforeEach, describe, expect, it, vi } from "vitest";
import { useAcceptanceProjects } from "@/components/approvals/use-acceptance-projects";

const mocks = vi.hoisted(() => ({
  useSWR: vi.fn(),
  fetchProjects: vi.fn(),
  store: { fetchStatus: "partial" as string, types: {} as Record<string, boolean> },
}));

vi.mock("swr", () => ({ default: mocks.useSWR }));
vi.mock("@/hooks/store/use-project", () => ({
  useProject: () => ({
    fetchProjects: mocks.fetchProjects,
    fetchStatus: mocks.store.fetchStatus,
    getProjectById: (id: string) => ({ is_issue_type_enabled: mocks.store.types[id] }),
  }),
}));
vi.mock("@/hooks/store/user/user-user", () => ({
  useUser: () => ({ projectsWithCreatePermissions: { typed: 20, plain: 15 } }),
}));

describe("useAcceptanceProjects", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mocks.useSWR.mockReturnValue({ error: undefined });
    mocks.store = { fetchStatus: "partial", types: {} };
  });

  it("fetches the full project list, which has the work item types setting", () => {
    useAcceptanceProjects("osm");

    const [key, fetcher] = mocks.useSWR.mock.calls[0];
    expect(key).toBe("WORKSPACE_PROJECTS_osm");
    fetcher();
    expect(mocks.fetchProjects).toHaveBeenCalledWith("osm");
  });

  it("does not answer while only the short list is loaded", () => {
    expect(useAcceptanceProjects("osm").isLoading).toBe(true);
  });

  it("offers the projects that use work item types once the full list is in", () => {
    mocks.store = { fetchStatus: "complete", types: { typed: true, plain: false } };

    expect(useAcceptanceProjects("osm")).toEqual({ projectIds: ["typed"], isLoading: false });
  });

  it("stops loading when the fetch fails", () => {
    mocks.useSWR.mockReturnValue({ error: new Error("offline") });

    expect(useAcceptanceProjects("osm").isLoading).toBe(false);
  });
});
