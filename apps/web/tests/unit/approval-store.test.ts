/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { describe, expect, it, vi } from "vitest";
import type { TApproval, TApprovalCorrectionRequest, TApprovalVersionDetail } from "@plane/types";
import { ApprovalStore } from "../../store/approval.store";

const approval = (extra: Partial<TApproval> = {}): TApproval => ({
  id: "a",
  issue_id: "i1",
  status: "in_approval",
  document_id: "d",
  current_version: 1,
  latest_version: null,
  steps: [],
  available_step_ids: [],
  my_available_step_ids: [],
  delegable_step_ids: [],
  can_configure: true,
  can_request_corrections: true,
  can_withdraw_version: false,
  ...extra,
});

const makeStore = () => {
  const service = {
    retrieve: vi.fn(async () => approval()),
    replaceWorkflow: vi.fn(async () => ({ ...approval({ status: "in_approval" }), reset: true, changed: true })),
    listVersions: vi.fn(async () => []),
    retrieveVersion: vi.fn(async () => ({ number: 1 }) as TApprovalVersionDetail),
    addVersion: vi.fn(async () => ({ number: 2 }) as TApprovalVersionDetail),
    approveStep: vi.fn(async () => approval({ status: "approved" })),
    requestCorrections: vi.fn(async () => approval({ status: "corrections_requested" })),
    listEvents: vi.fn(async () => []),
    approverSuggestions: vi.fn(async () => ({
      raci_enabled: true,
      source: "issue" as const,
      departments: [],
      people: [],
    })),
    delegates: vi.fn(async () => ({ candidates: [{ id: "u2", department_id: "d1" }] })),
    delegateStep: vi.fn(async () => approval({ delegable_step_ids: ["s1"] })),
    withdrawVersion: vi.fn(async () => approval({ status: "preparation", current_version: null })),
    deleteVersion: vi.fn(async () => ({ ...approval({ status: "in_approval" }), remote_file_remains: true })),
    answerCorrections: vi.fn(async () => ({ id: "r1" }) as TApprovalCorrectionRequest),
  };
  return { store: new ApprovalStore(service), service };
};

describe("ApprovalStore", () => {
  it("keeps the acceptance of each work item", async () => {
    const { store } = makeStore();
    expect(store.getApproval("i1")).toBeUndefined();
    await store.fetchApproval("w", "p", "i1");
    expect(store.getApproval("i1")?.status).toBe("in_approval");
  });

  it("replaces the acceptance with what an approval answers, and drops what was fetched about its versions", async () => {
    const { store } = makeStore();
    await store.fetchApproval("w", "p", "i1");
    await store.fetchVersions("w", "p", "i1");
    await store.fetchVersionDetail("w", "p", "i1", 1);
    await store.fetchEvents("w", "p", "i1");
    expect(store.getVersions("i1")).toEqual([]);

    await store.approveStep("w", "p", "i1", "s1");

    expect(store.getApproval("i1")?.status).toBe("approved");
    expect(store.getVersions("i1")).toBeUndefined();
    expect(store.getVersionDetail("i1", 1)).toBeUndefined();
    expect(store.getEvents("i1")).toBeUndefined();
  });

  it("does not mix up work items when it drops versions", async () => {
    const { store } = makeStore();
    await store.fetchVersions("w", "p", "i1");
    await store.fetchVersions("w", "p", "i2");
    await store.requestCorrections("w", "p", "i1", "Fix");
    expect(store.getVersions("i2")).toEqual([]);
    expect(store.getApproval("i1")?.status).toBe("corrections_requested");
  });

  it("stores the acceptance of a workflow change without the answer's extra fields", async () => {
    const { store } = makeStore();
    const result = await store.replaceWorkflow("w", "p", "i1", []);
    expect(result.reset).toBe(true);
    expect(store.getApproval("i1")).not.toHaveProperty("reset");
  });

  it("reads the acceptance again after adding a version", async () => {
    const { store, service } = makeStore();
    await store.addVersion("w", "p", "i1", "dv2");
    expect(service.addVersion).toHaveBeenCalledWith("w", "p", "i1", "dv2");
    expect(service.retrieve).toHaveBeenCalledTimes(1);
    expect(store.getApproval("i1")).toBeDefined();
  });

  it("drops the versions when a fetch finds the acceptance moved on", async () => {
    const { store, service } = makeStore();
    await store.fetchApproval("w", "p", "i1");
    await store.fetchVersions("w", "p", "i1");
    service.retrieve.mockResolvedValueOnce(approval({ current_version: 2 }));
    await store.fetchApproval("w", "p", "i1");
    expect(store.getVersions("i1")).toBeUndefined();
  });

  it("leaves the acceptance as it was when a request is refused", async () => {
    const { store, service } = makeStore();
    await store.fetchApproval("w", "p", "i1");
    service.approveStep.mockRejectedValueOnce({ error_code: "step_not_available" });
    await expect(store.approveStep("w", "p", "i1", "s1")).rejects.toMatchObject({ error_code: "step_not_available" });
    expect(store.getApproval("i1")?.status).toBe("in_approval");
  });

  it("replaces the acceptance with what a delegation answers, and drops the history", async () => {
    const { store, service } = makeStore();
    await store.fetchEvents("w", "p", "i1");
    await store.delegateStep("w", "p", "i1", "s1", "u2");
    expect(service.delegateStep).toHaveBeenCalledWith("w", "p", "i1", "s1", "u2");
    expect(store.getApproval("i1")?.delegable_step_ids).toEqual(["s1"]);
    expect(store.getEvents("i1")).toBeUndefined();
  });

  it("leaves the acceptance as it was when a delegation is refused", async () => {
    const { store, service } = makeStore();
    await store.fetchApproval("w", "p", "i1");
    service.delegateStep.mockRejectedValueOnce({ error_code: "step_decided" });
    await expect(store.delegateStep("w", "p", "i1", "s1", "u2")).rejects.toMatchObject({ error_code: "step_decided" });
    expect(store.getApproval("i1")?.delegable_step_ids).toEqual([]);
  });

  it("reads the candidates of a delegation and the suggestions without keeping them", async () => {
    const { store } = makeStore();
    expect(await store.fetchDelegates("w", "p", "i1", "s1")).toEqual([{ id: "u2", department_id: "d1" }]);
    expect((await store.fetchApproverSuggestions("w", "p", "i1")).raci_enabled).toBe(true);
  });

  it("takes the withdrawn version out of the acceptance and drops what was fetched about its versions", async () => {
    const { store, service } = makeStore();
    await store.fetchApproval("w", "p", "i1");
    await store.fetchVersions("w", "p", "i1");

    await store.withdrawVersion("w", "p", "i1", 1);

    expect(service.withdrawVersion).toHaveBeenCalledWith("w", "p", "i1", 1);
    expect(store.getApproval("i1")?.status).toBe("preparation");
    expect(store.getApproval("i1")?.current_version).toBeNull();
    expect(store.getVersions("i1")).toBeUndefined();
  });

  it("reads the versions and the history again after a file was removed, as neither status nor version moved", async () => {
    const { store, service } = makeStore();
    await store.fetchApproval("w", "p", "i1");

    const result = await store.deleteVersion("w", "p", "i1", 1, "Another client's artwork");

    expect(service.deleteVersion).toHaveBeenCalledWith("w", "p", "i1", 1, "Another client's artwork");
    expect(result.remoteFileRemains).toBe(true);
    expect(store.getApproval("i1")).not.toHaveProperty("remote_file_remains");
    expect(service.listVersions).toHaveBeenCalledTimes(1);
    expect(service.listEvents).toHaveBeenCalledTimes(1);
    expect(store.getVersions("i1")).toEqual([]);
    expect(store.getEvents("i1")).toEqual([]);
  });

  it("drops the versions and the history after answers, so they are read again", async () => {
    const { store, service } = makeStore();
    await store.fetchVersionDetail("w", "p", "i1", 2);
    await store.fetchEvents("w", "p", "i1");

    await store.answerCorrections("w", "p", "i1", "r1", [{ outcome: "fixed" }]);

    expect(service.answerCorrections).toHaveBeenCalledWith("w", "p", "i1", "r1", [{ outcome: "fixed" }]);
    expect(store.getVersionDetail("i1", 2)).toBeUndefined();
    expect(store.getEvents("i1")).toBeUndefined();
  });
});
