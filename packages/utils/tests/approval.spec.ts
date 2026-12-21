/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

/* oxlint-disable no-map-spread -- the tests build changed copies of drafts */
import { createHash } from "node:crypto";
import { describe, expect, it } from "vitest";
import type { TApprovalStep, TApprovalVersionDetail, TApprovalVersionSummary } from "@plane/types";
import {
  buildVersionRows,
  describeUnlock,
  draftFromSteps,
  draftToPayload,
  getApprovalBarLabel,
  getApprovalEventParams,
  getDependents,
  getMissingPrerequisites,
  getMyAvailableSteps,
  getRestartAllState,
  getTodayISO,
  isStepOverdue,
  moveDraftStep,
  newDraftStep,
  removeDraftStep,
  rowsOfCurrentSteps,
  rowsOfVersion,
  ruleStepOfCurrent,
  setRestartAll,
  validateDraft,
  wouldResetApprovals,
} from "../src/approval";
import { Sha256, sha256OfBlob } from "../src/sha256";

const step = (id: string, extra: Partial<TApprovalStep> = {}): TApprovalStep => ({
  id,
  issue_id: `issue-${id}`,
  sequence_id: 1,
  name: id,
  approver_id: "anna",
  due_date: null,
  unlock_mode: "sequential",
  depends_on: [],
  restart_on_new_version: true,
  status: "locked",
  decision: null,
  ...extra,
});

// README: Treść from the start; Prawne and Brand need Treść; Prepress needs both; Właściciel always available
const workedExample = (): TApprovalStep[] => [
  step("tresc", { name: "Treść", unlock_mode: "custom" }),
  step("prawne", { name: "Prawne", unlock_mode: "custom", depends_on: ["tresc"] }),
  step("brand", { name: "Brand", unlock_mode: "custom", depends_on: ["tresc"] }),
  step("prepress", { name: "Prepress", unlock_mode: "custom", depends_on: ["prawne", "brand"] }),
  step("wlasciciel", { name: "Właściciel", unlock_mode: "always" }),
];

describe("describeUnlock", () => {
  const rules = workedExample().map(ruleStepOfCurrent);
  it("words each unlock rule of the worked example", () => {
    expect(describeUnlock(rules, rules[0]!)).toEqual({ kind: "from_start" });
    expect(describeUnlock(rules, rules[3]!)).toEqual({ kind: "after", stepIds: ["prawne", "brand"] });
    expect(describeUnlock(rules, rules[4]!)).toEqual({ kind: "always" });
  });

  it("words a sequential step as waiting for all earlier ones", () => {
    const sequential = [step("a"), step("b")].map(ruleStepOfCurrent);
    expect(describeUnlock(sequential, sequential[1]!)).toEqual({ kind: "sequential" });
  });
});

describe("validateDraft", () => {
  it("accepts the worked example", () => {
    expect(validateDraft(draftFromSteps(workedExample()))).toEqual([]);
  });

  it("refuses an empty workflow", () => {
    expect(validateDraft([])).toEqual([{ code: "empty_workflow" }]);
  });

  it("asks for a name and an approver at the step that lacks them", () => {
    const draft = [newDraftStep("new-1", "", "")];
    expect(validateDraft(draft)).toEqual([
      { code: "name_required", stepKey: "new-1" },
      { code: "approver_required", stepKey: "new-1" },
    ]);
  });

  it("finds a cycle between two custom steps", () => {
    const draft = draftFromSteps([
      step("a", { unlock_mode: "custom", depends_on: ["b"] }),
      step("b", { unlock_mode: "custom", depends_on: ["a"] }),
    ]);
    expect(validateDraft(draft).map((issue) => issue.code)).toContain("cycle");
  });

  it("finds a cycle that a sequential step closes", () => {
    // the sequential step b waits for a; a waits for b
    const draft = draftFromSteps([step("a", { unlock_mode: "custom", depends_on: ["b"] }), step("b")]);
    expect(validateDraft(draft).map((issue) => issue.code)).toContain("cycle");
  });

  it("refuses a step that waits for itself and one that waits for a step that is gone", () => {
    const draft = draftFromSteps([
      step("a", { unlock_mode: "custom", depends_on: ["a"] }),
      step("b", { unlock_mode: "custom", depends_on: ["gone"] }),
    ]);
    expect(validateDraft(draft)).toEqual(
      expect.arrayContaining([
        { code: "self_dependency", stepKey: "a" },
        { code: "missing_dependency", stepKey: "b" },
      ])
    );
  });

  it("ignores conditions of a step that is not custom", () => {
    const draft = draftFromSteps([step("a", { unlock_mode: "always", depends_on: ["gone"] })]);
    expect(validateDraft(draft)).toEqual([]);
  });
});

describe("removing and moving steps", () => {
  it("does not remove a step another step waits for, nor the last step", () => {
    const draft = draftFromSteps(workedExample());
    expect(getDependents(draft, "tresc").map((item) => item.key)).toEqual(["prawne", "brand"]);
    expect(removeDraftStep(draft, "tresc")).toBe(draft);
    expect(removeDraftStep(draft, "wlasciciel")).toHaveLength(4);
    const single = draftFromSteps([step("a")]);
    expect(removeDraftStep(single, "a")).toBe(single);
  });

  it("moves a step up and down, and stays put at the ends", () => {
    const draft = draftFromSteps([step("a"), step("b"), step("c")]);
    expect(moveDraftStep(draft, "c", -1).map((item) => item.key)).toEqual(["a", "c", "b"]);
    expect(moveDraftStep(draft, "a", 1).map((item) => item.key)).toEqual(["b", "a", "c"]);
    expect(moveDraftStep(draft, "a", -1)).toBe(draft);
    expect(moveDraftStep(draft, "c", 1)).toBe(draft);
  });
});

describe("restart switches", () => {
  it("reports all, none or some, and the bulk switch sets every step", () => {
    const draft = draftFromSteps([step("a"), step("b", { restart_on_new_version: false })]);
    expect(getRestartAllState(draft)).toBe("some");
    expect(getRestartAllState(setRestartAll(draft, true))).toBe("all");
    expect(getRestartAllState(setRestartAll(draft, false))).toBe("none");
  });
});

describe("draftToPayload", () => {
  it("sends the id of an old step and the key of a new one, and conditions for custom steps only", () => {
    const draft = [
      ...draftFromSteps([step("a", { unlock_mode: "always", depends_on: ["x"] })]),
      { ...newDraftStep("new-1", "bartek", "2027-01-15"), name: " Legal ", mode: "custom" as const, dependsOn: ["a"] },
    ];
    expect(draftToPayload(draft)).toEqual([
      {
        id: "a",
        name: "a",
        approver_id: "anna",
        due_date: null,
        unlock_mode: "always",
        depends_on: [],
        restart_on_new_version: true,
      },
      {
        key: "new-1",
        name: "Legal",
        approver_id: "bartek",
        due_date: "2027-01-15",
        unlock_mode: "custom",
        depends_on: ["a"],
        restart_on_new_version: true,
      },
    ]);
  });
});

describe("wouldResetApprovals", () => {
  const before = () => draftFromSteps(workedExample());

  it("keeps decisions when only due dates or restart switches change", () => {
    const after = before().map((item) => ({ ...item, dueDate: "2027-02-01", restart: false }));
    expect(wouldResetApprovals(before(), after)).toBe(false);
  });

  it("resets when the order, a name, an approver or an unlock condition changes", () => {
    expect(wouldResetApprovals(before(), moveDraftStep(before(), "prawne", 1))).toBe(true);
    expect(
      wouldResetApprovals(
        before(),
        before().map((item) => (item.key === "brand" ? { ...item, name: "B" } : item))
      )
    ).toBe(true);
    expect(
      wouldResetApprovals(
        before(),
        before().map((item) => (item.key === "brand" ? { ...item, approverId: "z" } : item))
      )
    ).toBe(true);
    expect(
      wouldResetApprovals(
        before(),
        before().map((item) => (item.key === "prepress" ? { ...item, dependsOn: ["brand"] } : item))
      )
    ).toBe(true);
  });

  it("resets when a step is added or removed", () => {
    expect(wouldResetApprovals(before(), [...before(), newDraftStep("new-1", "anna", "")])).toBe(true);
    expect(wouldResetApprovals(before(), removeDraftStep(before(), "wlasciciel"))).toBe(true);
  });

  it("counts a changed unlock mode even when the prerequisites stay the same", () => {
    const sequential = draftFromSteps([step("a"), step("b")]);
    const asCustom = sequential.map((item) =>
      item.key === "b" ? { ...item, mode: "custom" as const, dependsOn: ["a"] } : item
    );
    // the mode differs, and the server counts that as a change
    expect(wouldResetApprovals(sequential, asCustom)).toBe(true);
  });
});

describe("steps of a version", () => {
  const version: TApprovalVersionDetail = {
    number: 1,
    is_latest: false,
    document_version_id: "dv",
    document_id: "d",
    document_version_number: 1,
    created_at: "2027-01-01T10:00:00Z",
    created_by: "owner",
    review_blocked: false,
    approved_at: null,
    approved_by: null,
    step_count: 2,
    decision_count: 1,
    withdrawn_at: null,
    withdrawn_by: null,
    file_removed_at: null,
    file_removed_by: null,
    file_removal_reason: "",
    can_delete: false,
    delete_needs_reason: false,
    previous_corrections: null,
    workflow: [
      { id: "a", name: "A", approver: "anna", due: "2027-01-05", restart: true, mode: "sequential", depends_on: [] },
      { id: "b", name: "B", approver: "bartek", due: null, restart: false, mode: "sequential", depends_on: [] },
    ],
    decisions: [
      {
        step_id: "a",
        decided_by: "anna",
        decided_at: "2027-01-02T10:00:00Z",
        carried: false,
        source_version: 1,
        carried_from_version: null,
      },
    ],
    correction_requests: [],
  };

  it("shows the decisions of the version and calls the rest incomplete", () => {
    const rows = rowsOfVersion(version);
    expect(rows.map((row) => [row.name, row.status])).toEqual([
      ["A", "approved"],
      ["B", "incomplete"],
    ]);
    expect(rows[0]!.decision?.decided_by).toBe("anna");
  });

  it("names the steps a row still waits for", () => {
    const rows = rowsOfVersion(version);
    expect(getMissingPrerequisites(rows, rows[1]!).map((row) => row.name)).toEqual([]);
    const current = rowsOfCurrentSteps([step("a"), step("b")]);
    expect(getMissingPrerequisites(current, current[1]!).map((row) => row.name)).toEqual(["a"]);
  });

  it("keeps the source version of a carried decision", () => {
    const rows = rowsOfCurrentSteps([
      step("a", {
        status: "approved",
        decision: {
          step_id: "a",
          decided_by: "anna",
          decided_at: "2027-01-02T10:00:00Z",
          carried: true,
          source_version: 1,
          carried_from_version: 2,
        },
      }),
    ]);
    expect(rows[0]!.decision).toMatchObject({ carried: true, source_version: 1, carried_from_version: 2 });
  });
});

describe("isStepOverdue", () => {
  it("is late only for an unapproved step past its due date", () => {
    expect(isStepOverdue({ dueDate: "2027-01-01", status: "available" }, "2027-01-02")).toBe(true);
    expect(isStepOverdue({ dueDate: "2027-01-02", status: "available" }, "2027-01-02")).toBe(false);
    expect(isStepOverdue({ dueDate: "2027-01-01", status: "approved" }, "2027-01-02")).toBe(false);
    expect(isStepOverdue({ dueDate: null, status: "locked" }, "2027-01-02")).toBe(false);
  });

  it("writes today in the local time zone", () => {
    expect(getTodayISO(new Date(2027, 0, 5, 23, 30))).toBe("2027-01-05");
  });
});

const summary = (number: number, extra: Partial<TApprovalVersionSummary> = {}): TApprovalVersionSummary => ({
  number,
  is_latest: false,
  document_version_id: `dv${number}`,
  document_id: "d",
  document_version_number: number,
  created_at: `2027-01-0${number}T10:00:00Z`,
  created_by: "owner",
  review_blocked: false,
  approved_at: null,
  approved_by: null,
  step_count: 5,
  decision_count: 2,
  withdrawn_at: null,
  withdrawn_by: null,
  file_removed_at: null,
  file_removed_by: null,
  file_removal_reason: "",
  can_delete: false,
  delete_needs_reason: false,
  ...extra,
});

describe("buildVersionRows", () => {
  it("shows a withdrawn version as withdrawn, however it ended", () => {
    const rows = buildVersionRows([
      summary(1, { is_latest: true }),
      summary(2, { withdrawn_at: "2027-01-03T10:00:00Z" }),
    ]);
    expect(rows.map((row) => [row.number, row.state, row.isLatest])).toEqual([
      [2, "withdrawn", false],
      [1, "in_approval", true],
    ]);
  });

  it("shows a version whose file was removed as removed, whether or not it was withdrawn with it", () => {
    const rows = buildVersionRows([
      summary(1, {
        file_removed_at: "2027-01-04T10:00:00Z",
        file_removed_by: "admin",
        file_removal_reason: "Wrong client",
      }),
      summary(2, {
        is_latest: true,
        withdrawn_at: "2027-01-05T10:00:00Z",
        file_removed_at: "2027-01-05T10:00:00Z",
      }),
      summary(3, { is_latest: true }),
    ]);
    expect(rows.map((row) => [row.number, row.state])).toEqual([
      [3, "in_approval"],
      [2, "removed"],
      [1, "removed"],
    ]);
    const removed = rows.find((row) => row.number === 1)!;
    expect(removed).toMatchObject({
      fileRemovedAt: "2027-01-04T10:00:00Z",
      fileRemovedBy: "admin",
      fileRemovalReason: "Wrong client",
    });
  });

  it("carries what the person may do with the file of each version", () => {
    const rows = buildVersionRows([summary(1, { can_delete: true, delete_needs_reason: true }), summary(2)]);
    expect(rows.map((row) => [row.number, row.canDelete, row.deleteNeedsReason])).toEqual([
      [2, false, false],
      [1, true, true],
    ]);
  });

  it("lists the newest first and marks only the latest as open", () => {
    const rows = buildVersionRows([summary(1), summary(2, { is_latest: true })], 3);
    expect(rows.map((row) => [row.number, row.state, row.approvedCount])).toEqual([
      [2, "in_approval", 3],
      [1, "older", 2],
    ]);
  });

  it("tells corrections requested and approved apart on the latest", () => {
    expect(buildVersionRows([summary(1, { is_latest: true, review_blocked: true })])[0]!.state).toBe("corrections");
    expect(buildVersionRows([summary(1, { is_latest: true, approved_at: "2027-01-03T10:00:00Z" })])[0]!.state).toBe(
      "approved"
    );
  });
});

describe("getApprovalBarLabel", () => {
  const steps = [
    step("a", { status: "approved" }),
    step("b", { status: "approved" }),
    step("c", { status: "approved" }),
    step("d"),
    step("e"),
  ];

  it("says how many steps of the latest version are approved", () => {
    expect(getApprovalBarLabel({ status: "in_approval", current_version: 2, steps })).toEqual({
      kind: "progress",
      version: 2,
      approved: 3,
      total: 5,
    });
  });

  it("says corrections were requested, and nothing before the first version", () => {
    expect(getApprovalBarLabel({ status: "corrections_requested", current_version: 2, steps })).toEqual({
      kind: "corrections",
    });
    expect(getApprovalBarLabel({ status: "preparation", current_version: null, steps })).toBeNull();
    expect(getApprovalBarLabel(undefined)).toBeNull();
  });
});

describe("getMyAvailableSteps", () => {
  it("keeps the person's available steps in workflow order", () => {
    const steps = [step("a"), step("b"), step("c")];
    expect(getMyAvailableSteps({ steps, my_available_step_ids: ["c", "a"] }).map((item) => item.id)).toEqual([
      "a",
      "c",
    ]);
  });
});

const bytesOf = (length: number) => Uint8Array.from({ length }, (_, index) => (index * 31 + 7) & 0xff);

describe("Sha256", () => {
  const hex = (bytes: Uint8Array) => createHash("sha256").update(bytes).digest("hex");

  it("matches the standard test vectors", () => {
    expect(new Sha256().digestHex()).toBe("e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855");
    expect(new Sha256().update(new TextEncoder().encode("abc")).digestHex()).toBe(
      "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    );
  });

  it("agrees with node:crypto around the block and padding boundaries", () => {
    for (const length of [1, 55, 56, 57, 63, 64, 65, 119, 120, 128, 1000, 70_000]) {
      const bytes = bytesOf(length);
      expect(new Sha256().update(bytes).digestHex(), `length ${length}`).toBe(hex(bytes));
    }
  });

  it("gives the same digest however the input is cut into pieces", () => {
    const bytes = bytesOf(10_000);
    const hash = new Sha256();
    for (let offset = 0; offset < bytes.length; offset += 777) hash.update(bytes.subarray(offset, offset + 777));
    expect(hash.digestHex()).toBe(hex(bytes));
  });

  it("hashes a Blob in slices and reports progress", async () => {
    const bytes = bytesOf(4 * 1024 * 1024 + 5);
    const progress: number[] = [];
    const digest = await sha256OfBlob(new Blob([bytes]), { onProgress: (done) => progress.push(done) });
    expect(digest).toBe(hex(bytes));
    expect(progress.at(-1)).toBe(bytes.length);
    expect(progress.length).toBe(2);
  }, 30_000);

  it("stops when aborted", async () => {
    const controller = new AbortController();
    controller.abort();
    await expect(sha256OfBlob(new Blob([bytesOf(10)]), { signal: controller.signal })).rejects.toBeDefined();
  });
});

describe("getApprovalEventParams", () => {
  it("reads the version, step and comment out of the payload", () => {
    expect(
      getApprovalEventParams({ version: 2, payload: { step_name: "Prawne", comment: "Fix the barcode" } })
    ).toEqual({ number: 2, step: "Prawne", comment: "Fix the barcode", kept: 0, steps: 0, count: 0, reason: "" });
  });

  it("counts the decisions a new version kept", () => {
    expect(getApprovalEventParams({ version: 3, payload: { number: 3, kept: 2, steps: 5 } })).toMatchObject({
      number: 3,
      kept: 2,
      steps: 5,
    });
  });

  it("falls back to the number in the payload and to empty values", () => {
    expect(getApprovalEventParams({ version: null, payload: { number: 4 } }).number).toBe(4);
    expect(getApprovalEventParams({ version: null, payload: {} })).toEqual({
      number: "",
      step: "",
      comment: "",
      kept: 0,
      steps: 0,
      count: 0,
      reason: "",
    });
  });

  it("reads the reason a file was removed for", () => {
    expect(getApprovalEventParams({ version: 2, payload: { reason: "Another client's artwork" } }).reason).toBe(
      "Another client's artwork"
    );
  });
});
