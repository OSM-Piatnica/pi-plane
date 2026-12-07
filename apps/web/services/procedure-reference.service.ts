/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { API_BASE_URL } from "@plane/constants";
import type { TProjectProcedureReferences } from "@plane/types";
import { APIService } from "@/services/api.service";

export class ProcedureReferenceService extends APIService {
  constructor() {
    super(API_BASE_URL);
  }

  /** The procedure step and form of every work item of the project that names one. */
  async listProjectReferences(workspaceSlug: string, projectId: string): Promise<TProjectProcedureReferences> {
    return this.get(`/api/workspaces/${workspaceSlug}/projects/${projectId}/procedure-references/`)
      .then((res) => res?.data)
      .catch((e) => {
        throw e?.response;
      });
  }
}

export const procedureReferenceService = new ProcedureReferenceService();
