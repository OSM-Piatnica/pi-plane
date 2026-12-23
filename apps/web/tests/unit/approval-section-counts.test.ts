/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { beforeEach, describe, expect, it, vi } from "vitest";
import { useSectionCounts } from "@/components/approvals/use-section-counts";
import { ApprovalListStore } from "@/store/approval-list.store";
import { ApprovalStore } from "@/store/approval.store";

const mocks = vi.hoisted(() => ({ useSWR: vi.fn(), fetchSectionCounts: vi.fn(), revision: 0 }));

vi.mock("swr", () => ({ default: mocks.useSWR }));
vi.mock("@/hooks/store/use-approval", () => ({ useApproval: () => ({ revision: mocks.revision }) }));
vi.mock("@/hooks/store/use-approval-list", () => ({
  useApprovalList: () => ({ sectionCounts: {}, fetchSectionCounts: mocks.fetchSectionCounts }),
}));

const lastKey = () => mocks.useSWR.mock.lastCall?.[0];

describe("useSectionCounts", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mocks.revision = 0;
  });

  it("asks for the counts on a page that does not load the list", () => {
    useSectionCounts("osm", "/osm/approvals/p/i/", false);

    mocks.useSWR.mock.lastCall?.[1]();
    expect(mocks.fetchSectionCounts).toHaveBeenCalledWith("osm");
  });

  it("asks again after an acceptance changes", () => {
    useSectionCounts("osm", "/osm/approvals/p/i/", false);
    const before = lastKey();
    mocks.revision = 1;
    useSectionCounts("osm", "/osm/approvals/p/i/", false);

    expect(lastKey()).not.toBe(before);
  });

  it("leaves the list page to the list itself", () => {
    useSectionCounts("osm", "/osm/approvals/", true);

    expect(lastKey()).toBeNull();
  });
});

describe("ApprovalListStore.fetchSectionCounts", () => {
  it("takes the counts and leaves the list alone", async () => {
    const counts = { all: 3, waiting: 1, owned: 2 };
    const listWorkspace = vi.fn().mockResolvedValue({ section_counts: counts, results: [{}], count: 3 });
    const store = new ApprovalListStore({ listWorkspace });

    await store.fetchSectionCounts("osm");

    expect(store.sectionCounts).toEqual(counts);
    expect(store.items).toEqual([]);
  });
});

describe("ApprovalStore.revision", () => {
  it("moves when an acceptance is read again, not the first time", async () => {
    const retrieve = vi.fn().mockResolvedValue({ status: "in_approval", current_version: 1 });
    const store = new ApprovalStore({ retrieve } as unknown as ConstructorParameters<typeof ApprovalStore>[0]);

    await store.fetchApproval("osm", "p", "i");
    expect(store.revision).toBe(0);
    await store.fetchApproval("osm", "p", "i");
    expect(store.revision).toBe(1);
  });
});
