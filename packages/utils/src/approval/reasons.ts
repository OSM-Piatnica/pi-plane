/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type {
  TApprovalAnswerOutcome,
  TApprovalAnswerPayload,
  TApprovalCorrectionItem,
  TApprovalCorrectionRequest,
  TApprovalPreviousCorrections,
} from "@plane/types";

/** Mirrors `MAX_ANSWER_LENGTH` of `plane/utils/approval/reasons.py`. */
export const MAX_ANSWER_LENGTH = 1000;

/** The owner's answer to one item, as typed: the outcome is null until one is chosen. */
export type TAnswerDraft = {
  /** A stable key for lists: the remark's ID, or `reason` for the request's own reason. */
  key: string;
  annotationId: string | null;
  outcome: TApprovalAnswerOutcome | null;
  text: string;
};

export const getItemKey = (item: Pick<TApprovalCorrectionItem, "annotation_id">): string =>
  item.annotation_id ?? "reason";

/** One draft for each item of a request, starting from the answers already given. */
export const buildAnswerDrafts = (request: Pick<TApprovalCorrectionRequest, "items">): TAnswerDraft[] =>
  request.items.map((item) => ({
    key: getItemKey(item),
    annotationId: item.annotation_id,
    outcome: item.answer?.outcome ?? null,
    text: item.answer?.text ?? "",
  }));

/** An item is ready when it has an outcome, an explanation has a text, and the text is not too long. */
export const isDraftValid = (draft: TAnswerDraft): boolean => {
  if (draft.outcome === null) return true;
  const text = draft.text.trim();
  if (text.length > MAX_ANSWER_LENGTH) return false;
  return draft.outcome === "fixed" || text.length > 0;
};

/** The answers can be sent: at least one item has an outcome, and none that has one is wrong. */
export const areDraftsReady = (drafts: TAnswerDraft[]): boolean =>
  drafts.some((draft) => draft.outcome !== null) && drafts.every(isDraftValid);

/** The body of the request: only the items that have an outcome (the others are left as they are). */
export const draftsToPayload = (drafts: TAnswerDraft[]): TApprovalAnswerPayload[] =>
  drafts
    .filter((draft): draft is TAnswerDraft & { outcome: TApprovalAnswerOutcome } => draft.outcome !== null)
    .map((draft) => {
      const payload: TApprovalAnswerPayload = {
        outcome: draft.outcome,
        text: draft.text.trim(),
      };
      if (draft.annotationId) payload.annotation_id = draft.annotationId;
      return payload;
    });

/** How many items of the requests have no answer yet. */
export const countUnansweredItems = (previous: TApprovalPreviousCorrections | null | undefined): number =>
  (previous?.requests ?? []).reduce((total, request) => total + request.items.filter((item) => !item.answer).length, 0);

/** The request the owner answers: the newest of the version before. */
export const getRequestToAnswer = (
  previous: TApprovalPreviousCorrections | null | undefined
): TApprovalCorrectionRequest | undefined => previous?.requests[previous.requests.length - 1];
