/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
// plane imports
import type { TApprovalAnswerOutcome, TApprovalCorrectionRequest } from "@plane/types";
import { areDraftsReady, buildAnswerDrafts, draftsToPayload } from "@plane/utils";
import type { TAnswerDraft } from "@plane/utils";

/** The answers the owner is typing for the items of a request for corrections, and whether they can be sent. */
export const useAnswerDrafts = (request: TApprovalCorrectionRequest) => {
  const [drafts, setDrafts] = useState<TAnswerDraft[]>(() => buildAnswerDrafts(request));

  const change = (key: string, patch: Partial<Pick<TAnswerDraft, "outcome" | "text">>) =>
    setDrafts((current) => current.map((draft) => (draft.key === key ? { ...draft, ...patch } : draft)));

  const setOutcome = (key: string, outcome: TApprovalAnswerOutcome) => change(key, { outcome });
  const setText = (key: string, text: string) => change(key, { text });

  return {
    drafts,
    setOutcome,
    setText,
    isReady: areDraftsReady(drafts),
    toPayload: () => draftsToPayload(drafts),
  };
};
