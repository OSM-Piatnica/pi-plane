/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { API_BASE_URL } from "@plane/constants";
import { APIService } from "@/services/api.service";

export type TMicrosoftTodoConnection = {
  /** Switched on in God mode (Integrations → Microsoft To Do); otherwise nothing is shown */
  available: boolean;
  connected: boolean;
  /** "needs_sign_in" when Microsoft no longer accepts the connection */
  status: "active" | "needs_sign_in" | null;
  account_email: string | null;
  last_synced_at: string | null;
};

export class MicrosoftTodoService extends APIService {
  constructor() {
    super(API_BASE_URL);
  }

  /** Where the browser goes to connect: the API sends it on to Microsoft */
  connectURL(): string {
    return `${API_BASE_URL}/auth/microsoft-todo/`;
  }

  async fetchConnection(): Promise<TMicrosoftTodoConnection> {
    return this.get(`/api/users/me/microsoft-todo/`)
      .then((response) => response?.data)
      .catch((error) => {
        throw error?.response?.data;
      });
  }

  async disconnect(): Promise<void> {
    return this.delete(`/api/users/me/microsoft-todo/`)
      .then(() => undefined)
      .catch((error) => {
        throw error?.response?.data;
      });
  }
}
