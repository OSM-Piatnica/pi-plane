/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { describe, expect, it } from "vitest";
import type { TWorkItemTemplateFormFields } from "@/app/(all)/[workspaceSlug]/(settings)/settings/(workspace)/work-item-templates/work-item-template-form.types";
import { buildWorkItemTemplatePayloadFromFormValues } from "@/app/(all)/[workspaceSlug]/(settings)/settings/(workspace)/work-item-templates/work-item-template-payload-helpers";

const values = (patch: Partial<TWorkItemTemplateFormFields>): TWorkItemTemplateFormFields => ({
  templateName: "Akceptacja opakowania",
  templateNote: "",
  projectId: null,
  workItemName: "",
  workItemDescriptionPlain: "",
  workflow: [],
  type_id: "type-task",
  state_id: "",
  priority: "none",
  assignee_ids: [],
  label_ids: [],
  cycle_id: null,
  module_ids: null,
  estimate_point: null,
  start_date: null,
  finish_date: null,
  target_date: null,
  ...patch,
});

describe("buildWorkItemTemplatePayloadFromFormValues", () => {
  it("keeps the type and has no workflow for an ordinary template", () => {
    const payload = buildWorkItemTemplatePayloadFromFormValues(values({}));
    expect(payload.type_id).toBe("type-task");
    expect(payload.workflow).toBeUndefined();
  });

  it("stores the steps and drops the type of a template that starts an acceptance", () => {
    const workflow = [
      { key: "a", name: "Technolog", approver_group_id: "g1", due_offset_days: 3 },
      { key: "b", name: "Jakość", approver_group_id: "g2", due_offset_days: null },
    ];
    const payload = buildWorkItemTemplatePayloadFromFormValues(values({ workflow }));
    expect(payload.workflow).toEqual(workflow);
    expect(payload.type_id).toBeNull();
  });
});
