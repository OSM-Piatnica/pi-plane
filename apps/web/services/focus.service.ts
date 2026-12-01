/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { API_BASE_URL } from "@plane/constants";
import type { TFocus } from "@plane/types";
import { APIService } from "@/services/api.service";

/** The focus lists of the person who asks (`docs/focus.md`) */
export class FocusService extends APIService {
  constructor() {
    super(API_BASE_URL);
  }

  /** `limit` is the number of work items per list (1 to 200; the API's default is 50) */
  async getWorkspaceFocus(workspaceSlug: string, limit?: number): Promise<TFocus> {
    try {
      const response = await this.get(`/api/workspaces/${workspaceSlug}/focus/`, limit ? { params: { limit } } : {});
      return response?.data;
    } catch (error) {
      throw (error as { response?: { data?: unknown } })?.response?.data;
    }
  }
}
