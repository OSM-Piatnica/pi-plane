/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import useSWR, { mutate } from "swr";
// plane imports
import type { TProcedureReference, TProjectProcedureReferences } from "@plane/types";
// services
import { procedureReferenceService } from "@/services/procedure-reference.service";

const EMPTY: Record<string, TProcedureReference> = {};

/** The SWR key of the procedure references of a project. */
export const getProcedureReferencesKey = (workspaceSlug: string, projectId: string) =>
  `PROCEDURE_REFERENCES_${workspaceSlug}_${projectId}`;

/** Fetch the references of a project again, after a property value of one of its work items was saved. */
export const revalidateProcedureReferences = (workspaceSlug: string | undefined, projectId: string | undefined) => {
  if (!workspaceSlug || !projectId) return;
  void mutate(getProcedureReferencesKey(workspaceSlug, projectId));
};

/**
 * The procedure step and form of the work items of a project, by work item id. Every row of a list calls this with
 * the same key, so SWR fetches once per project. Nothing is fetched while `enabled` is false (the project has the
 * feature off).
 */
export const useProcedureReferences = (
  workspaceSlug: string | undefined,
  projectId: string | undefined,
  enabled: boolean
) => {
  const { data, isLoading } = useSWR<TProjectProcedureReferences>(
    enabled && workspaceSlug && projectId ? getProcedureReferencesKey(workspaceSlug, projectId) : null,
    workspaceSlug && projectId
      ? () => procedureReferenceService.listProjectReferences(workspaceSlug, projectId)
      : null,
    { revalidateIfStale: false, revalidateOnFocus: false, shouldRetryOnError: false }
  );
  return { references: data?.references ?? EMPTY, isLoading };
};
