/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { describe, expect, it } from "vitest";
import type { TApproval, TApprovalVersionDetail, TApprovalVersionSummary } from "@plane/types";
import type { TApprovalVersionRow } from "../src/approval";
import {
  getAcceptanceControls,
  getApprovalRevision,
  getBannerTone,
  getCompareList,
  getPanelStepRows,
  getRemarkTarget,
  getShownVersion,
  getUnlockModeChange,
  toggleDependency,
} from "../src/approval";

const approval = (extra: Partial<TApproval> = {}): TApproval => ({
  id: "a1",
  issue_id: "i1",
  status: "in_approval",
  document_id: "d1",
  current_version: 2,
  latest_version: null,
  steps: [],
  available_step_ids: [],
  my_available_step_ids: [],
  delegable_step_ids: [],
  can_configure: false,
  can_request_corrections: false,
  can_withdraw_version: false,
  ...extra,
});

const latest = (extra: Partial<TApprovalVersionSummary> = {}) =>
  ({
    number: 2,
    decision_count: 3,
    document_id: "d1",
    document_version_number: 4,
    ...extra,
  }) as TApprovalVersionSummary;

describe("getApprovalRevision", () => {
  it("is none without an acceptance", () => {
    expect(getApprovalRevision(undefined)).toBe("none");
  });

  it("joins status, version and decision count", () => {
    expect(getApprovalRevision(approval({ latest_version: latest() }))).toBe("in_approval:2:3");
    expect(getApprovalRevision(approval({ current_version: null }))).toBe("in_approval:null:0");
  });
});

describe("getShownVersion", () => {
  it("shows the latest when nothing is picked", () => {
    expect(getShownVersion(undefined, 3)).toEqual({ shownNumber: 3, isViewingOlder: false });
  });

  it("is viewing an older version only when the picked one is below the latest", () => {
    expect(getShownVersion(1, 3)).toEqual({ shownNumber: 1, isViewingOlder: true });
    expect(getShownVersion(3, 3).isViewingOlder).toBe(false);
  });

  it("has no version before the first", () => {
    expect(getShownVersion(undefined, undefined)).toEqual({ shownNumber: undefined, isViewingOlder: false });
  });
});

describe("getPanelStepRows", () => {
  const detail = {
    workflow: [
      { id: "s1", name: "One", approver: "u1", due: null, mode: "sequential", depends_on: [], restart: false },
    ],
    decisions: [],
  } as unknown as TApprovalVersionDetail;

  it("takes the current steps for the latest version", () => {
    expect(getPanelStepRows({ steps: [] }, false, detail)).toEqual([]);
  });

  it("is empty while an older version loads", () => {
    expect(getPanelStepRows({ steps: [] }, true, undefined)).toEqual([]);
  });

  it("takes the older version's own copy of the workflow", () => {
    const rows = getPanelStepRows({ steps: [] }, true, detail);
    expect(rows.map((row) => [row.id, row.status])).toEqual([["s1", "incomplete"]]);
  });
});

describe("getAcceptanceControls", () => {
  const base = { disabled: false, canUpload: true, availableStepCount: 1 };

  it("shows everything the person may do", () => {
    const controls = getAcceptanceControls({
      ...base,
      approval: approval({ can_configure: true, can_request_corrections: true }),
    });
    expect(controls).toEqual({
      showConfigure: true,
      showProgress: true,
      showUpload: true,
      uploadIsPrimary: false,
      showApprove: true,
      showRequestCorrections: true,
    });
  });

  it("shows nothing that changes anything when the work item is disabled", () => {
    const controls = getAcceptanceControls({
      ...base,
      disabled: true,
      approval: approval({ can_configure: true, can_request_corrections: true }),
    });
    expect(controls).toMatchObject({
      showConfigure: false,
      showUpload: false,
      showApprove: false,
      showRequestCorrections: false,
    });
  });

  it("needs the upload permission and a step to approve", () => {
    const controls = getAcceptanceControls({
      approval: approval({ can_configure: true }),
      disabled: false,
      canUpload: false,
      availableStepCount: 0,
    });
    expect(controls).toMatchObject({ showUpload: false, showApprove: false });
  });

  it("pauses approving after corrections were requested and makes the upload primary", () => {
    const controls = getAcceptanceControls({ ...base, approval: approval({ status: "corrections_requested" }) });
    expect(controls).toMatchObject({ showApprove: false, uploadIsPrimary: true, showProgress: true });
  });

  it("hides the progress in preparation, where the upload is primary", () => {
    const controls = getAcceptanceControls({ ...base, approval: approval({ status: "preparation" }) });
    expect(controls).toMatchObject({ showProgress: false, uploadIsPrimary: true });
  });
});

describe("getRemarkTarget", () => {
  it("is the file version of the latest version", () => {
    expect(getRemarkTarget({ latest_version: latest() })).toEqual({ documentId: "d1", number: 4 });
  });

  it("is none without a latest version, a document or a file version", () => {
    expect(getRemarkTarget({ latest_version: null })).toBeUndefined();
    expect(getRemarkTarget({ latest_version: latest({ document_id: null }) })).toBeUndefined();
    expect(getRemarkTarget({ latest_version: latest({ document_version_number: null }) })).toBeUndefined();
  });

  it("accepts file version 0", () => {
    expect(getRemarkTarget({ latest_version: latest({ document_version_number: 0 }) })?.number).toBe(0);
  });
});

describe("getBannerTone", () => {
  it("has a tone for every status but in_approval", () => {
    expect(getBannerTone("in_approval")).toBeUndefined();
    expect(getBannerTone("corrections_requested")).toBe("danger");
    expect(getBannerTone("approved")).toBe("success");
    expect(getBannerTone("preparation")).toBe("neutral");
  });
});

describe("getCompareList", () => {
  const row = (number: number) => ({ number }) as TApprovalVersionRow;
  const rows = [row(1), row(2), row(3)];

  it("leaves out the opened version and those without a file", () => {
    const list = getCompareList(
      rows,
      2,
      (r) => (r.number === 3 ? undefined : `src-${r.number}`),
      (r) => r.number
    );
    expect(list).toEqual([{ source: "src-1", version: 1 }]);
  });

  it("keeps every version with a file when none is opened", () => {
    expect(
      getCompareList(
        rows,
        undefined,
        (r) => `src-${r.number}`,
        (r) => r.number
      )
    ).toHaveLength(3);
  });
});

describe("getUnlockModeChange", () => {
  it("keeps the prerequisites only for the custom rule", () => {
    const step = { dependsOn: ["a"] };
    expect(getUnlockModeChange(step, "custom")).toEqual({ mode: "custom", dependsOn: ["a"] });
    expect(getUnlockModeChange(step, "sequential")).toEqual({ mode: "sequential", dependsOn: [] });
    expect(getUnlockModeChange(step, "always")).toEqual({ mode: "always", dependsOn: [] });
  });
});

describe("toggleDependency", () => {
  it("adds and removes a prerequisite", () => {
    expect(toggleDependency(["a"], "b", true)).toEqual(["a", "b"]);
    expect(toggleDependency(["a", "b"], "a", false)).toEqual(["b"]);
  });
});
