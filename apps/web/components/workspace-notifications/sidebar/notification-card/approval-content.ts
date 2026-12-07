/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

// The phrase of each acceptance event (the verb of an inbox entry whose field is `approval`)
export const APPROVAL_NOTIFICATION_TEXT_KEYS: Record<string, string> = {
  version_added: "notification.content.approval_version_added",
  step_unlocked: "notification.content.approval_step_unlocked",
  step_approved: "notification.content.approval_step_approved",
  corrections_requested: "notification.content.approval_corrections_requested",
  approved: "notification.content.approval_approved",
  delegated: "notification.content.approval_delegated",
  corrections_answered: "notification.content.approval_corrections_answered",
  version_withdrawn: "notification.content.approval_version_withdrawn",
  escalated: "notification.content.approval_escalated",
};

/**
 * What the inbox shows for an acceptance event (roadmap step C5): the phrase of the event and its value, which is the
 * version number, or the step for the events about a step. An event this app does not know reads as a new version.
 */
export const getApprovalNotificationContent = ({
  verb,
  newValue,
  t,
}: {
  verb: string | undefined;
  newValue: string | undefined;
  t: (key: string) => string;
}) => ({
  action: t(APPROVAL_NOTIFICATION_TEXT_KEYS[verb ?? ""] ?? APPROVAL_NOTIFICATION_TEXT_KEYS.version_added),
  value: newValue,
});
