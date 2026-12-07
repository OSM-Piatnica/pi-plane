/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { TPairedDateNotice } from "@plane/utils";
import type { TRelationEstimateWarning } from "@/helpers/work-item-date-mode.helper";

/**
 * When the server fills a work item's other planning date for the first finish/due entry (or
 * explains why it did not), the store reports it here and the toaster tells the user, with Undo.
 * A tiny bus keeps the MobX store free of React and translations.
 */
export type TWorkItemDateNoticeEvent = {
  issueId: string;
  notices: TPairedDateNotice[];
  /** Reverts only the defaulted field, leaving the user's own edit in place. */
  undo?: () => Promise<void>;
};

export type TWorkItemDateNoticeListener = (event: TWorkItemDateNoticeEvent) => void;

const listeners = new Set<TWorkItemDateNoticeListener>();

/** Subscribes to the notices; returns the unsubscribe. */
export const onWorkItemDateNotice = (listener: TWorkItemDateNoticeListener) => {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
};

export const emitWorkItemDateNotice = (event: TWorkItemDateNoticeEvent) => {
  listeners.forEach((listener) => listener(event));
};

/**
 * Relations broken only through an estimated finish (date mode "start known") are saved, not refused: the store
 * reports them here and the toaster warns.
 */
export type TRelationWarningListener = (warnings: TRelationEstimateWarning[]) => void;

const relationWarningListeners = new Set<TRelationWarningListener>();

/** Subscribes to the relation warnings; returns the unsubscribe. */
export const onRelationWarnings = (listener: TRelationWarningListener) => {
  relationWarningListeners.add(listener);
  return () => {
    relationWarningListeners.delete(listener);
  };
};

export const emitRelationWarnings = (warnings: TRelationEstimateWarning[]) => {
  if (warnings.length === 0) return;
  relationWarningListeners.forEach((listener) => listener(warnings));
};
