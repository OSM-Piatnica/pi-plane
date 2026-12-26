/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { API_BASE_URL } from "@plane/constants";
import { APIService } from "@/services/api.service";

/** How the API says, after the trip to Microsoft, how connecting went (added to the page the person came back to) */
export const MICROSOFT_TODO_RESULT_PARAM = "microsoft_todo";

/** The current page without the result parameter: where the person comes back to after Microsoft */
export function currentPathForMicrosoftTodo(): string {
  const url = new URL(window.location.href);
  url.searchParams.delete(MICROSOFT_TODO_RESULT_PARAM);
  return `${url.pathname}${url.search}`;
}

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

  /** Where the browser goes to connect: the API sends it on to Microsoft, and back to ``nextPath`` afterwards */
  connectURL(nextPath?: string): string {
    const query = nextPath ? `?${new URLSearchParams({ next_path: nextPath }).toString()}` : "";
    return `${API_BASE_URL}/auth/microsoft-todo/${query}`;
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
