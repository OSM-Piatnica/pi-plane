/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { TGanttDateRollup, TInitiative } from "@plane/types";
import type { TInitiativeTreeNode } from "@/helpers/initiatives";

/**
 * The rows of the initiatives roadmap (`docs/initiatives.md`, "Roadmap"): each goal, its initiatives and their
 * projects, then the initiatives without a goal with their projects.
 *
 * - "goal" and "initiative" rows carry their own dates; a side they have no date for is taken from what is below
 *   them (the rollup), and such a bar is drawn hatched and cannot be dragged.
 * - "project" rows carry the project's own start and target dates, read only.
 * - "hidden" is one row per initiative that has projects the person may not see: only their number, never their names
 *   or dates (the API does not send them either).
 */
export type TRoadmapRowKind = "goal" | "initiative" | "project" | "hidden";

/** What the rollup bracket of a row spans: the projects of an initiative, or the initiatives of a goal */
export type TRoadmapRollupOf = "projects" | "initiatives";

export type TRoadmapRow = {
  /** The block id on the chart; a project in two initiatives has a row (and an id) under each */
  id: string;
  kind: TRoadmapRowKind;
  name: string;
  /** The goal or initiative of the row; for a project or hidden row, the initiative it sits under */
  initiativeId: string;
  projectId?: string;
  /** Indentation in the sidebar: 0 for goals and initiatives without a goal */
  depth: number;
  sort_order: number | null;
  start_date: string | null;
  target_date: string | null;
  /** Rows below this one, for the fold button; 0 when there is nothing to fold */
  childCount: number;
  /** The number of projects the person may not see (hidden rows only) */
  hiddenCount?: number;
  isArchived?: boolean;
  rollup?: TGanttDateRollup;
  rollupOf?: TRoadmapRollupOf;
};

/** What the roadmap needs of a project; the project store's `TProject` fits */
export type TRoadmapProject = {
  id: string;
  name: string;
  start_date?: string | null;
  target_date?: string | null;
  archived_at?: string | null;
};

export const roadmapRowId = {
  goal: (goalId: string) => `goal:${goalId}`,
  initiative: (initiativeId: string) => `initiative:${initiativeId}`,
  project: (initiativeId: string, projectId: string) => `project:${initiativeId}:${projectId}`,
  hidden: (initiativeId: string) => `hidden:${initiativeId}`,
};

type TSpan = { start_date: string | null; target_date: string | null };

/** The earliest start and the latest end of the spans; a side is null when no span has a date for it */
export const spanOf = (spans: readonly TSpan[]): TSpan => {
  let start: string | null = null;
  let target: string | null = null;
  for (const span of spans) {
    // dates are ISO "YYYY-MM-DD" strings, so they compare as text
    if (span.start_date && (!start || span.start_date < start)) start = span.start_date;
    if (span.target_date && (!target || span.target_date > target)) target = span.target_date;
  }
  return { start_date: start, target_date: target };
};

/**
 * The span of an initiative's projects: the earliest start date and the latest target date of the projects the person
 * may see. An archived project is listed but left out, as it is left out of the progress.
 */
const projectRollup = (projects: readonly (TRoadmapProject | undefined)[]): TGanttDateRollup => {
  const counted = projects.filter((project): project is TRoadmapProject => !!project && !project.archived_at);
  const span = spanOf(
    counted.map((project) => ({ start_date: project.start_date ?? null, target_date: project.target_date ?? null }))
  );
  return { ...span, children_count: projects.length, descendants_count: projects.length };
};

/** Where an initiative sits on the axis: its own date on each side it has one, else its projects' span */
const effectiveSpan = (initiative: TInitiative, rollup: TGanttDateRollup | undefined): TSpan => ({
  start_date: initiative.start_date ?? rollup?.start_date ?? null,
  target_date: initiative.target_date ?? rollup?.target_date ?? null,
});

/**
 * Builds the rows in display order. `collapsedIds` holds the goals and initiatives whose rows below are folded away;
 * a folded row keeps its own bar and rollup.
 */
export const buildRoadmapRows = (
  tree: readonly TInitiativeTreeNode[],
  getProject: (projectId: string) => TRoadmapProject | undefined,
  collapsedIds: ReadonlySet<string> = new Set()
): TRoadmapRow[] => {
  const rows: TRoadmapRow[] = [];

  const initiativeRows = (initiative: TInitiative, depth: number, isHidden: boolean) => {
    const projects = initiative.project_ids.map((projectId) => getProject(projectId));
    const rollup = initiative.project_ids.length > 0 ? projectRollup(projects) : undefined;
    const below: TRoadmapRow[] = initiative.project_ids.map((projectId, index) => {
      const project = projects[index];
      return {
        id: roadmapRowId.project(initiative.id, projectId),
        kind: "project",
        name: project?.name ?? "",
        initiativeId: initiative.id,
        projectId,
        depth: depth + 1,
        sort_order: null,
        start_date: project?.start_date ?? null,
        target_date: project?.target_date ?? null,
        childCount: 0,
        isArchived: !!project?.archived_at,
      };
    });
    if (initiative.hidden_project_count > 0)
      below.push({
        id: roadmapRowId.hidden(initiative.id),
        kind: "hidden",
        name: "",
        initiativeId: initiative.id,
        depth: depth + 1,
        sort_order: null,
        start_date: null,
        target_date: null,
        childCount: 0,
        hiddenCount: initiative.hidden_project_count,
      });
    const row: TRoadmapRow = {
      id: roadmapRowId.initiative(initiative.id),
      kind: "initiative",
      name: initiative.name,
      initiativeId: initiative.id,
      depth,
      sort_order: initiative.sort_order,
      start_date: initiative.start_date,
      target_date: initiative.target_date,
      childCount: below.length,
      rollup,
      rollupOf: rollup ? "projects" : undefined,
    };
    return {
      row,
      below: isHidden || collapsedIds.has(initiative.id) ? [] : below,
      span: effectiveSpan(initiative, rollup),
    };
  };

  for (const node of tree) {
    if (!node.goal) {
      for (const initiative of node.initiatives) {
        const { row, below } = initiativeRows(initiative, 0, false);
        rows.push(row, ...below);
      }
      continue;
    }
    const goal = node.goal;
    const isFolded = collapsedIds.has(goal.id);
    const children = node.initiatives.map((initiative) => initiativeRows(initiative, 1, isFolded));
    const span = spanOf(children.map((child) => child.span));
    rows.push({
      id: roadmapRowId.goal(goal.id),
      kind: "goal",
      name: goal.name,
      initiativeId: goal.id,
      depth: 0,
      sort_order: goal.sort_order,
      start_date: goal.start_date,
      target_date: goal.target_date,
      childCount: node.initiatives.length,
      rollup:
        node.initiatives.length > 0
          ? { ...span, children_count: node.initiatives.length, descendants_count: node.initiatives.length }
          : undefined,
      rollupOf: node.initiatives.length > 0 ? "initiatives" : undefined,
    });
    if (!isFolded) for (const child of children) rows.push(child.row, ...child.below);
  }
  return rows;
};

/** Where a row leads: the goal or initiative in the app, the project's work items; a hidden row leads nowhere */
export const getRoadmapRowHref = (
  workspaceSlug: string,
  row: Pick<TRoadmapRow, "kind" | "initiativeId" | "projectId">
): string | undefined => {
  if (row.kind === "goal" || row.kind === "initiative") return `/${workspaceSlug}/initiatives/${row.initiativeId}`;
  if (row.kind === "project" && row.projectId) return `/${workspaceSlug}/projects/${row.projectId}/issues`;
  return undefined;
};

/** Goals and initiatives carry their own dates, which the people of the Initiatives app may change on the chart */
export const isRoadmapRowEditable = (row: Pick<TRoadmapRow, "kind"> | undefined): boolean =>
  row?.kind === "goal" || row?.kind === "initiative";
