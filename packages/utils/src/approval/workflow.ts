/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { TApprovalSnapshotStep, TApprovalStep, TApprovalStepPayload, TApprovalUnlockMode } from "@plane/types";

/**
 * The workflow of an acceptance on the client: the rules of `plane.utils.approval.engine` (a port of the Studio
 * opakowań prototype's `workflow.js`) that the editor needs to explain and check a change before the server does.
 * The server stays the judge; these checks only save a round trip and say which step is wrong.
 */

/** What every step shape (current step, version snapshot, editor draft) has in common. */
export type TWorkflowRuleStep = { id: string; mode: TApprovalUnlockMode; dependsOn: string[] };

/** A step in the editor. `key` is its `id` when it exists on the server, a client-made key while it is new. */
export type TWorkflowDraftStep = {
  key: string;
  /** Set for a step that exists on the server. */
  id?: string;
  name: string;
  approverId: string;
  /** `YYYY-MM-DD`, empty for none. */
  dueDate: string;
  mode: TApprovalUnlockMode;
  /** Keys of the steps this step waits for; used only when `mode` is `custom`. */
  dependsOn: string[];
  restart: boolean;
};

export type TWorkflowIssueCode =
  | "empty_workflow"
  | "name_required"
  | "approver_required"
  | "self_dependency"
  | "missing_dependency"
  | "cycle";

export type TWorkflowIssue = { code: TWorkflowIssueCode; stepKey?: string };

/** Mirrors `MAX_STEPS` of `plane/utils/approval/service.py`. */
export const MAX_WORKFLOW_STEPS = 50;

const ruleStepOfDraft = (step: TWorkflowDraftStep): TWorkflowRuleStep => ({
  id: step.key,
  mode: step.mode,
  dependsOn: step.dependsOn,
});

export const ruleStepOfCurrent = (step: TApprovalStep): TWorkflowRuleStep => ({
  id: step.id,
  mode: step.unlock_mode,
  dependsOn: step.depends_on,
});

export const ruleStepOfSnapshot = (step: TApprovalSnapshotStep): TWorkflowRuleStep => ({
  id: step.id,
  mode: step.mode,
  dependsOn: step.depends_on,
});

/** `prerequisites`: the IDs of the steps that must be approved before `step` can be. */
export const getPrerequisites = (steps: TWorkflowRuleStep[], step: TWorkflowRuleStep): string[] => {
  if (step.mode === "always") return [];
  if (step.mode === "custom") return [...step.dependsOn];
  const index = steps.findIndex((other) => other.id === step.id);
  return steps.slice(0, Math.max(index, 0)).map((other) => other.id);
};

/**
 * `validateWorkflow` for the editor: every problem there is, so each can be shown at its step. A sequential step waits
 * for all earlier steps, so it can close a cycle as well.
 */
export const validateDraft = (draft: TWorkflowDraftStep[]): TWorkflowIssue[] => {
  if (draft.length === 0) return [{ code: "empty_workflow" }];
  const issues: TWorkflowIssue[] = [];
  const ruleSteps = draft.map(ruleStepOfDraft);
  const ids = new Set(draft.map((step) => step.key));
  for (const step of draft) {
    if (!step.name.trim()) issues.push({ code: "name_required", stepKey: step.key });
    if (!step.approverId) issues.push({ code: "approver_required", stepKey: step.key });
  }
  const graph = new Map<string, string[]>();
  for (const step of draft) {
    const prerequisites = getPrerequisites(ruleSteps, ruleStepOfDraft(step));
    graph.set(step.key, prerequisites);
    for (const id of prerequisites) {
      if (id === step.key) issues.push({ code: "self_dependency", stepKey: step.key });
      else if (!ids.has(id)) issues.push({ code: "missing_dependency", stepKey: step.key });
    }
  }
  const visiting = new Set<string>();
  const done = new Set<string>();
  const cyclic = new Set<string>();
  const visit = (key: string) => {
    if (visiting.has(key)) {
      cyclic.add(key);
      return;
    }
    if (done.has(key)) return;
    visiting.add(key);
    for (const prerequisite of graph.get(key) ?? []) {
      if (ids.has(prerequisite) && prerequisite !== key) visit(prerequisite);
    }
    visiting.delete(key);
    done.add(key);
  };
  for (const step of draft) visit(step.key);
  for (const key of cyclic) issues.push({ code: "cycle", stepKey: key });
  return issues;
};

/** The steps whose own conditions name `key`: such a step cannot be removed until those conditions are removed. */
export const getDependents = (draft: TWorkflowDraftStep[], key: string): TWorkflowDraftStep[] =>
  draft.filter((step) => step.mode === "custom" && step.dependsOn.includes(key));

export const moveDraftStep = (draft: TWorkflowDraftStep[], key: string, direction: -1 | 1): TWorkflowDraftStep[] => {
  const index = draft.findIndex((step) => step.key === key);
  const target = index + direction;
  if (index < 0 || target < 0 || target >= draft.length) return draft;
  const next = [...draft];
  [next[index], next[target]] = [next[target]!, next[index]!];
  return next;
};

/** Removes a step; refused (the draft is returned as it is) while another step's conditions name it. */
export const removeDraftStep = (draft: TWorkflowDraftStep[], key: string): TWorkflowDraftStep[] => {
  if (draft.length <= 1 || getDependents(draft, key).length > 0) return draft;
  return draft.filter((step) => step.key !== key);
};

/** The bulk restart switch: on when every step restarts, off when none does, mixed otherwise. */
export const getRestartAllState = (draft: TWorkflowDraftStep[]): "all" | "none" | "some" => {
  const restarting = draft.filter((step) => step.restart).length;
  if (restarting === 0) return "none";
  return restarting === draft.length ? "all" : "some";
};

export const setRestartAll = (draft: TWorkflowDraftStep[], restart: boolean): TWorkflowDraftStep[] =>
  draft.map((step) => ({ ...step, restart }));

export const draftFromSteps = (steps: TApprovalStep[]): TWorkflowDraftStep[] =>
  steps.map((step) => ({
    key: step.id,
    id: step.id,
    name: step.name,
    approverId: step.approver_id ?? "",
    dueDate: step.due_date ?? "",
    mode: step.unlock_mode,
    dependsOn: [...step.depends_on],
    restart: step.restart_on_new_version,
  }));

export const newDraftStep = (key: string, approverId: string, dueDate: string): TWorkflowDraftStep => ({
  key,
  name: "",
  approverId,
  dueDate,
  mode: "sequential",
  dependsOn: [],
  restart: true,
});

/** The body of `PUT .../approval/workflow/`. Conditions are sent for `custom` steps only. */
export const draftToPayload = (draft: TWorkflowDraftStep[]): TApprovalStepPayload[] =>
  draft.map((step) => ({
    ...(step.id ? { id: step.id } : { key: step.key }),
    name: step.name.trim(),
    approver_id: step.approverId,
    due_date: step.dueDate || null,
    unlock_mode: step.mode,
    depends_on: step.mode === "custom" ? step.dependsOn : [],
    restart_on_new_version: step.restart,
  }));

const sameSet = (a: string[], b: string[]) =>
  a.length === b.length && a.toSorted().join("|") === b.toSorted().join("|");

/**
 * Whether saving `after` over `before` resets the approvals of the latest version: the test of `configureLatest`.
 * The order, names, approvers and unlock conditions count, and so does adding or removing a step; due dates and
 * restart switches do not.
 */
export const wouldResetApprovals = (before: TWorkflowDraftStep[], after: TWorkflowDraftStep[]): boolean => {
  if (before.length !== after.length) return true;
  const beforeRules = before.map(ruleStepOfDraft);
  const afterRules = after.map(ruleStepOfDraft);
  return before.some((old, index) => {
    const next = after[index]!;
    return (
      old.key !== next.key ||
      old.name !== next.name.trim() ||
      old.approverId !== next.approverId ||
      old.mode !== next.mode ||
      !sameSet(getPrerequisites(beforeRules, beforeRules[index]!), getPrerequisites(afterRules, afterRules[index]!))
    );
  });
};

/** Whether the draft differs from the saved workflow in anything, due dates and restart switches included. */
export const isDraftChanged = (before: TWorkflowDraftStep[], after: TWorkflowDraftStep[]): boolean =>
  JSON.stringify(draftToPayload(before)) !== JSON.stringify(draftToPayload(after));

export type TUnlockDescription =
  | { kind: "always" }
  | { kind: "sequential" }
  | { kind: "from_start" }
  | { kind: "after"; stepIds: string[] };

/**
 * What a step waits for, as the panel words it: "always available", "after all earlier steps", "from the start, no
 * conditions" or "after" the steps in `stepIds`.
 */
export const describeUnlock = (steps: TWorkflowRuleStep[], step: TWorkflowRuleStep): TUnlockDescription => {
  if (step.mode === "always") return { kind: "always" };
  if (step.mode !== "custom") return { kind: "sequential" };
  const prerequisites = getPrerequisites(steps, step);
  return prerequisites.length > 0 ? { kind: "after", stepIds: prerequisites } : { kind: "from_start" };
};

/** The changes to a step when its unlock rule changes: only the custom rule keeps its prerequisites. */
export const getUnlockModeChange = (
  step: Pick<TWorkflowDraftStep, "dependsOn">,
  mode: TApprovalUnlockMode
): Pick<TWorkflowDraftStep, "mode" | "dependsOn"> => ({
  mode,
  dependsOn: mode === "custom" ? step.dependsOn : [],
});

/** The prerequisites of a step after one of the other steps is checked or unchecked. */
export const toggleDependency = (dependsOn: string[], key: string, checked: boolean): string[] =>
  checked ? [...dependsOn, key] : dependsOn.filter((existing) => existing !== key);
