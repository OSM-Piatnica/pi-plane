/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { describe, expect, it } from "vitest";
import type { TInitiative } from "@plane/types";
import {
  buildRoadmapRows,
  getRoadmapRowHref,
  isRoadmapRowEditable,
  roadmapRowId,
  spanOf,
} from "@/helpers/initiative-roadmap";
import type { TRoadmapProject } from "@/helpers/initiative-roadmap";
import { buildInitiativeTree } from "@/helpers/initiatives";
import type { RootStore } from "@/store/root.store";
import { InitiativesTimeLineStore } from "@/store/timeline/initiatives-timeline.store";

const progress = { total_issues: 0, backlog: 0, unstarted: 0, started: 0, completed: 0, cancelled: 0 };

const make = (id: string, overrides: Partial<TInitiative> = {}): TInitiative => ({
  id,
  workspace: "w1",
  kind: "initiative",
  parent: null,
  name: id,
  description: "",
  description_html: "<p></p>",
  lead: null,
  start_date: null,
  target_date: null,
  status: "planned",
  health: null,
  logo_props: {},
  color: "",
  sort_order: 1,
  metric_name: "",
  metric_unit: "",
  metric_start: null,
  metric_target: null,
  metric_current: null,
  metric_progress: null,
  created_at: "2026-11-01T00:00:00Z",
  updated_at: "2026-11-01T00:00:00Z",
  created_by: null,
  progress,
  progress_is_partial: false,
  hidden_project_count: 0,
  project_ids: [],
  epic_ids: [],
  hidden_epic_count: 0,
  initiative_ids: [],
  epic_progress: progress,
  epic_progress_is_partial: false,
  ...overrides,
});

const projects: Record<string, TRoadmapProject> = {
  p1: { id: "p1", name: "Alpha", start_date: "2026-01-10", target_date: "2026-03-31" },
  p2: { id: "p2", name: "Beta", start_date: "2026-02-01", target_date: "2026-06-30" },
  p3: { id: "p3", name: "Undated" },
  old: { id: "old", name: "Old", start_date: "2020-01-01", target_date: "2030-01-01", archived_at: "2026-01-01" },
};
const getProject = (id: string) => projects[id];

describe("spanOf", () => {
  it("takes the earliest start and the latest end, each side on its own", () => {
    expect(
      spanOf([
        { start_date: "2026-02-01", target_date: null },
        { start_date: null, target_date: "2026-05-01" },
        { start_date: "2026-01-01", target_date: "2026-03-01" },
      ])
    ).toEqual({ start_date: "2026-01-01", target_date: "2026-05-01" });
    expect(spanOf([])).toEqual({ start_date: null, target_date: null });
  });
});

describe("buildRoadmapRows", () => {
  const goal = make("g", { kind: "goal", start_date: "2026-01-01", target_date: "2026-12-31" });
  const withGoal = make("i1", { parent: "g", project_ids: ["p1", "p2"], hidden_project_count: 2 });
  const loose = make("i2", { project_ids: ["p3"], start_date: "2026-04-01", target_date: "2026-04-30" });
  const tree = buildInitiativeTree([goal, withGoal, loose]);

  it("lists each goal, its initiatives and their projects, then the initiatives without a goal", () => {
    const rows = buildRoadmapRows(tree, getProject);
    expect(rows.map((row) => [row.id, row.depth])).toEqual([
      [roadmapRowId.goal("g"), 0],
      [roadmapRowId.initiative("i1"), 1],
      [roadmapRowId.project("i1", "p1"), 2],
      [roadmapRowId.project("i1", "p2"), 2],
      [roadmapRowId.hidden("i1"), 2],
      [roadmapRowId.initiative("i2"), 0],
      [roadmapRowId.project("i2", "p3"), 1],
    ]);
  });

  it("gives projects their own dates and an undated project no dates", () => {
    const rows = buildRoadmapRows(tree, getProject);
    const alpha = rows.find((row) => row.id === roadmapRowId.project("i1", "p1"));
    expect(alpha).toMatchObject({ name: "Alpha", start_date: "2026-01-10", target_date: "2026-03-31" });
    const undated = rows.find((row) => row.id === roadmapRowId.project("i2", "p3"));
    expect(undated).toMatchObject({ start_date: null, target_date: null });
  });

  it("rolls an initiative up from its projects and a goal from its initiatives", () => {
    const rows = buildRoadmapRows(tree, getProject);
    const initiative = rows.find((row) => row.id === roadmapRowId.initiative("i1"));
    expect(initiative).toMatchObject({ start_date: null, target_date: null, rollupOf: "projects" });
    expect(initiative?.rollup).toMatchObject({
      start_date: "2026-01-10",
      target_date: "2026-06-30",
      children_count: 2,
    });
    const goalRow = rows.find((row) => row.id === roadmapRowId.goal("g"));
    expect(goalRow).toMatchObject({ start_date: "2026-01-01", target_date: "2026-12-31", rollupOf: "initiatives" });
    expect(goalRow?.rollup).toMatchObject({ start_date: "2026-01-10", target_date: "2026-06-30" });
  });

  it("uses an initiative's own dates over its projects' for the goal's span", () => {
    const own = make("i3", { parent: "g", project_ids: ["p1"], start_date: "2025-12-01", target_date: null });
    const rows = buildRoadmapRows(buildInitiativeTree([goal, own]), getProject);
    expect(rows[0].rollup).toMatchObject({ start_date: "2025-12-01", target_date: "2026-03-31" });
  });

  it("shows hidden projects as a count only, with no name, id or dates", () => {
    const hidden = buildRoadmapRows(tree, getProject).find((row) => row.kind === "hidden");
    expect(hidden).toMatchObject({ hiddenCount: 2, name: "", start_date: null, target_date: null });
    expect(hidden?.projectId).toBeUndefined();
  });

  it("lists an archived project but leaves it out of the rollup", () => {
    const initiative = make("i4", { project_ids: ["p1", "old"] });
    const rows = buildRoadmapRows(buildInitiativeTree([initiative]), getProject);
    expect(rows.find((row) => row.projectId === "old")?.isArchived).toBe(true);
    expect(rows[0].rollup).toMatchObject({ start_date: "2026-01-10", target_date: "2026-03-31", children_count: 2 });
  });

  it("lists a project not in the store without a name or dates and leaves it out of the rollup", () => {
    const initiative = make("i5", { project_ids: ["missing"] });
    const rows = buildRoadmapRows(buildInitiativeTree([initiative]), getProject);
    expect(rows[1]).toMatchObject({ name: "", start_date: null, target_date: null });
    expect(rows[0].rollup).toMatchObject({ start_date: null, target_date: null });
  });

  it("gives a project in two initiatives a row under each", () => {
    const a = make("a", { project_ids: ["p1"] });
    const b = make("b", { project_ids: ["p1"], sort_order: 2 });
    const ids = buildRoadmapRows(buildInitiativeTree([a, b]), getProject).map((row) => row.id);
    expect(ids).toContain(roadmapRowId.project("a", "p1"));
    expect(ids).toContain(roadmapRowId.project("b", "p1"));
  });

  it("folds the rows below a collapsed goal or initiative, keeping its rollup", () => {
    expect(buildRoadmapRows(tree, getProject, new Set(["g"])).map((row) => row.id)).toEqual([
      roadmapRowId.goal("g"),
      roadmapRowId.initiative("i2"),
      roadmapRowId.project("i2", "p3"),
    ]);
    const rows = buildRoadmapRows(tree, getProject, new Set(["i1"]));
    expect(rows.map((row) => row.id)).not.toContain(roadmapRowId.project("i1", "p1"));
    expect(rows.find((row) => row.id === roadmapRowId.initiative("i1"))?.rollup?.start_date).toBe("2026-01-10");
  });
});

describe("row helpers", () => {
  it("leads goals and initiatives to the app, projects to their work items, hidden rows nowhere", () => {
    expect(getRoadmapRowHref("ws", { kind: "goal", initiativeId: "g" })).toBe("/ws/initiatives/g");
    expect(getRoadmapRowHref("ws", { kind: "project", initiativeId: "i", projectId: "p" })).toBe(
      "/ws/projects/p/issues"
    );
    expect(getRoadmapRowHref("ws", { kind: "hidden", initiativeId: "i" })).toBeUndefined();
  });

  it("lets only goals and initiatives be dragged", () => {
    expect(isRoadmapRowEditable({ kind: "goal" })).toBe(true);
    expect(isRoadmapRowEditable({ kind: "initiative" })).toBe(true);
    expect(isRoadmapRowEditable({ kind: "project" })).toBe(false);
    expect(isRoadmapRowEditable({ kind: "hidden" })).toBe(false);
    expect(isRoadmapRowEditable(undefined)).toBe(false);
  });
});

describe("InitiativesTimeLineStore", () => {
  const build = () => {
    const goal = make("g", { kind: "goal" });
    const initiative = make("i1", { parent: "g", project_ids: ["p1"], hidden_project_count: 1 });
    const rootStore = {
      initiative: { tree: buildInitiativeTree([goal, initiative]) },
      projectRoot: { project: { getProjectById: getProject } },
    } as unknown as RootStore;
    return new InitiativesTimeLineStore(rootStore);
  };

  it("builds a block per row, a bar without own dates taking them from below", () => {
    const store = build();
    store.setBlockIds(store.rowIds);
    const initiativeBlock = store.getBlockById(roadmapRowId.initiative("i1"));
    expect(initiativeBlock.rollup).toMatchObject({ is_start_inferred: true, is_target_inferred: true });
    expect(store.getBlockById(roadmapRowId.project("i1", "p1"))).toMatchObject({
      start_date: "2026-01-10",
      target_date: "2026-03-31",
    });
    const hidden = store.getBlockById(roadmapRowId.hidden("i1"));
    expect(hidden).toMatchObject({ start_date: undefined, target_date: undefined, name: "" });
  });

  it("folds and unfolds the rows below a goal", () => {
    const store = build();
    expect(store.rowIds).toHaveLength(4);
    store.toggleCollapsed("g");
    expect(store.isCollapsed("g")).toBe(true);
    expect(store.rowIds).toEqual([roadmapRowId.goal("g")]);
    store.toggleCollapsed("g");
    expect(store.rowIds).toHaveLength(4);
  });
});
