/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

/** The keys of the two properties procedure references add to a project's default work item type. */
export const PROCEDURE_REFERENCE_KEYS = ["procedure_ref", "form_ref"] as const;
export type TProcedureReferenceKey = (typeof PROCEDURE_REFERENCE_KEYS)[number];

/** The procedure step and form of one work item; a missing one is null. */
export type TProcedureReference = Record<TProcedureReferenceKey, string | null>;

/** What the procedure references endpoint of a project answers. */
export type TProjectProcedureReferences = {
  /** Whether the project has procedure references switched on. */
  enabled: boolean;
  /** By work item id, only the work items that name a step or a form. */
  references: Record<string, TProcedureReference>;
};
