/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { EUserPermissions } from "@plane/constants";
import { EUserWorkspaceRoles } from "@plane/types";
import type { TInitiative, TInitiativeProgress } from "@plane/types";

/** The share of the work items that are done (completed or cancelled), as a whole percentage */
export const getInitiativeProgressPercentage = (progress: TInitiativeProgress | undefined): number => {
  if (!progress || progress.total_issues <= 0) return 0;
  return Math.floor(((progress.completed + progress.cancelled) / progress.total_issues) * 100);
};

const byPosition = (a: TInitiative, b: TInitiative) =>
  a.sort_order - b.sort_order || b.created_at.localeCompare(a.created_at);

export type TInitiativeTreeNode = {
  /** The goal, or undefined for the initiatives that have no goal */
  goal: TInitiative | undefined;
  initiatives: TInitiative[];
};

/**
 * The goals with their initiatives, in list order, then the initiatives without a goal (and those
 * whose goal is not in the list). Used by the sidebar tree and the grouped list.
 */
export const buildInitiativeTree = (items: readonly TInitiative[]): TInitiativeTreeNode[] => {
  const goals = items.filter((item) => item.kind === "goal").toSorted(byPosition);
  const goalIds = new Set(goals.map((goal) => goal.id));
  const initiatives = items.filter((item) => item.kind === "initiative").toSorted(byPosition);
  const nodes: TInitiativeTreeNode[] = goals.map((goal) => ({
    goal,
    initiatives: initiatives.filter((item) => item.parent === goal.id),
  }));
  const loose = initiatives.filter((item) => !item.parent || !goalIds.has(item.parent));
  if (loose.length > 0) nodes.push({ goal: undefined, initiatives: loose });
  return nodes;
};

/** Deleting is for a workspace admin, the lead and the person who created it (as the API decides) */
export const canDeleteInitiative = (
  initiative: Pick<TInitiative, "lead" | "created_by">,
  userId: string | undefined,
  workspaceRole: EUserWorkspaceRoles | number | undefined
): boolean => {
  if (workspaceRole === EUserWorkspaceRoles.ADMIN) return true;
  if (!userId || workspaceRole !== EUserWorkspaceRoles.MEMBER) return false;
  return initiative.lead === userId || initiative.created_by === userId;
};

/**
 * Whether the person may link or unlink a project or its Epics: a workspace admin always, anybody
 * else with at least the Member role in the project. Mirrors `project_access` in the API, which
 * has the last word.
 */
export const canLinkInProject = (
  workspaceRole: EUserWorkspaceRoles | number | undefined,
  projectRole: EUserPermissions | number | undefined
): boolean => {
  if (workspaceRole === EUserWorkspaceRoles.ADMIN) return true;
  return projectRole !== undefined && projectRole >= EUserPermissions.MEMBER;
};

/** The initiatives in tree order (each goal's initiatives, then those without a goal): the groups of the project list */
export const getInitiativeOrder = (tree: readonly TInitiativeTreeNode[]): string[] =>
  tree.flatMap((node) => node.initiatives.map((initiative) => initiative.id));

/** The initiatives of each goal, for a goal in the project list's initiative filter */
export const getInitiativeIdsByGoal = (tree: readonly TInitiativeTreeNode[]): Record<string, string[]> =>
  Object.fromEntries(
    tree.flatMap((node) => (node.goal ? [[node.goal.id, node.initiatives.map((initiative) => initiative.id)]] : []))
  );

/** Workspace admins and members read initiatives; the API refuses guests (`docs/initiatives.md`) */
export const canReadInitiatives = (workspaceRole: EUserWorkspaceRoles | number | undefined): boolean =>
  workspaceRole === EUserWorkspaceRoles.ADMIN || workspaceRole === EUserWorkspaceRoles.MEMBER;

/** What a person typed into a number field of the target metric: empty is null, anything else not a number is invalid */
export type TMetricInput = { valid: true; value: number | null } | { valid: false };

/**
 * Reads a value of the target metric. Takes a point or a comma as the decimal separator and ignores
 * spaces (also non-breaking) between digit groups; empty text is an empty value, not zero.
 */
export const parseMetricInput = (text: string): TMetricInput => {
  const cleaned = text.replace(/[\s  ]/g, "").replace(",", ".");
  if (cleaned === "") return { valid: true, value: null };
  if (!/^[-+]?(\d+\.?\d*|\.\d+)$/.test(cleaned)) return { valid: false };
  const value = Number(cleaned);
  // the API stores 14 whole digits and 6 decimals
  if (!Number.isFinite(value) || Math.abs(value) >= 1e14) return { valid: false };
  return { valid: true, value };
};

/** A value of the target metric for an input field: no thousands separator, a point for the decimals */
export const metricValueToInput = (value: number | null | undefined): string =>
  value === null || value === undefined ? "" : String(value);

/** A value of the target metric with its unit, in the grouping of the language; "-" while it is empty */
export const formatMetricValue = (value: number | null | undefined, unit: string, locale?: string): string => {
  if (value === null || value === undefined) return "-";
  const number = new Intl.NumberFormat(locale, { maximumFractionDigits: 6 }).format(value);
  return unit ? `${number} ${unit}` : number;
};

/** The whole percentage of the way covered towards the target (rounded down), or undefined while it cannot be said */
export const getMetricPercentage = (initiative: Pick<TInitiative, "metric_progress">): number | undefined =>
  initiative.metric_progress ? Math.floor(initiative.metric_progress.percent) : undefined;

/** Whether the metric has a name and the three values, so that a figure can be shown */
export const hasMetricProgress = (initiative: Pick<TInitiative, "metric_name" | "metric_progress">): boolean =>
  !!initiative.metric_name && initiative.metric_progress !== null;

/**
 * The message of a failed initiative request: the API answers `{ error }` or, for a refused
 * field, `{ field: [message] }`. Anything else gets the general message.
 */
export const getInitiativeErrorMessage = (error: unknown, t: (key: string) => string): string => {
  if (error && typeof error === "object") {
    const body = error as Record<string, unknown>;
    if (typeof body.error === "string") return body.error;
    for (const value of Object.values(body)) {
      if (typeof value === "string") return value;
      if (Array.isArray(value) && typeof value[0] === "string") return value[0];
    }
  }
  return t("initiatives.toast.error");
};
