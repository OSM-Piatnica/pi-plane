/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

type TTranslate = (key: string, params?: Record<string, unknown>) => string;

/** Body of a rejected workspace invitation request. The service rethrows it as a plain object, not an Error. */
type TInviteErrorBody = {
  error?: string;
  error_code?: string;
  email?: string;
  workspace_users?: { member?: { display_name?: string } }[];
};

const PREFIX = "workspace_settings.settings.members";

/**
 * Turns the API's rejection of an invitation request into a message in the user's language.
 * The API sends a stable `error_code` next to its English `error` text; an unknown code falls back to that text.
 */
export const getInviteErrorMessage = (error: unknown, t: TTranslate): string | undefined => {
  const body = (error ?? {}) as TInviteErrorBody;

  switch (body.error_code) {
    case "ALREADY_MEMBERS": {
      const members = (body.workspace_users ?? []).map((user) => user.member?.display_name).filter(Boolean);
      if (members.length > 0) return t(`${PREFIX}.invite_already_members`, { members: members.join(", ") });
      return body.error;
    }
    case "EMAILS_REQUIRED":
      return t(`${PREFIX}.invite_error_emails_required`);
    case "INVALID_EMAILS_PAYLOAD":
      return t(`${PREFIX}.invite_error_invalid_payload`);
    case "INVALID_EMAIL":
      return body.email ? t(`${PREFIX}.invite_error_invalid_email`, { email: body.email }) : body.error;
    case "ROLE_TOO_HIGH":
      return t(`${PREFIX}.invite_error_role_too_high`);
    case "ONLY_ROLE_UPDATABLE":
      return t(`${PREFIX}.invite_error_only_role_updatable`);
    default:
      return body.error;
  }
};
