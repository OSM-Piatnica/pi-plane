/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

/**
 * What a bot token can do:
 * - `read`: read-only token of the workspace's service account, which is a member of every project of the workspace
 *   (including projects created later), for the Copilot connector;
 * - `act_as`: token for MCP, which runs every request as the person named in the X-Plane-Act-As header, with that
 *   person's permissions, and reaches only the person's own work items (the project lead: also the unassigned
 *   ones); see plane.utils.act_as_scope in the API.
 */
export type TInstanceServiceTokenAccess = "read" | "act_as";

/** A bot token created in God Mode */
export type TInstanceServiceToken = {
  id: string;
  access: TInstanceServiceTokenAccess;
  label: string;
  description: string;
  workspace: string | null;
  workspace_detail: { id: string; name: string; slug: string } | null;
  /** the last four characters, to tell tokens apart; the whole token is shown only when it is created */
  token_hint: string;
  is_active: boolean;
  is_expired: boolean;
  expired_at: string | null;
  last_used: string | null;
  created_at: string;
  created_by_detail: { id: string; display_name: string; email: string | null } | null;
  /** how many projects the service account belongs to, i.e. how many projects the token can read; null for `act_as` */
  project_count: number | null;
};

export type TInstanceServiceTokenCreate = {
  /** workspace id or slug */
  workspace: string;
  label: string;
  description?: string;
  /** `read` when left out */
  access?: TInstanceServiceTokenAccess;
  /** ISO date or date-time; empty for a token that does not expire */
  expired_at?: string | null;
};

/** Returned once, right after the token is created */
export type TInstanceServiceTokenCreated = TInstanceServiceToken & { token: string };
