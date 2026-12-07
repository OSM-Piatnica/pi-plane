/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { TApprovalEvent, TApproverSuggestion } from "@plane/types";

/** The most suggestions shown next to an approver picker; the rest stays one search away in the picker itself. */
export const MAX_VISIBLE_SUGGESTIONS = 6;

/**
 * The suggestions to show for a step (roadmap step C8a): the server's order, without the person already chosen for
 * it, and at most `limit`. People who already approve another step keep their place at the end, as the server ranks.
 */
export const getVisibleSuggestions = (
  people: TApproverSuggestion[] | undefined,
  currentApproverId: string | null | undefined,
  limit: number = MAX_VISIBLE_SUGGESTIONS
): TApproverSuggestion[] => (people ?? []).filter((person) => person.id !== currentApproverId).slice(0, limit);

/** Whether "Delegate" is offered on a step: only on the latest version, and for a step the server lists as the caller's. */
export const canDelegateStep = (
  delegableStepIds: readonly string[] | undefined,
  stepId: string,
  isCurrent: boolean
): boolean => isCurrent && !!delegableStepIds?.includes(stepId);

const idOf = (value: unknown): string => (typeof value === "string" ? value : "");

/** The approver a step had and the one it was handed to, out of the payload of a `delegated` event (empty if missing). */
export const getDelegationParties = (event: Pick<TApprovalEvent, "payload">): { from: string; to: string } => ({
  from: idOf(event.payload?.from),
  to: idOf(event.payload?.to),
});
