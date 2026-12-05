/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useMemo, useRef, useState } from "react";
// plane imports
import {
  getDependents,
  getRestartAllState,
  isDraftChanged,
  moveDraftStep,
  newDraftStep,
  removeDraftStep,
  setRestartAll,
  validateDraft,
  wouldResetApprovals,
} from "@plane/utils";
import type { TApprovalUnlockMode } from "@plane/types";
import type { TWorkflowDraftStep } from "@plane/utils";

export const UNLOCK_MODES: TApprovalUnlockMode[] = ["sequential", "custom", "always"];

export type TUnlockOption = { value: TApprovalUnlockMode; label: string };

type TDraftParams = {
  initial: TWorkflowDraftStep[];
  latest: { number: number; decisionCount: number } | null;
  /** The approver of a step added here, and its due date. */
  defaultApproverId: string;
  defaultDueDate: string;
};

/**
 * The workflow being edited: the draft and the changes a person makes to it, what the server would refuse (`issues`),
 * whether it changed and whether saving it would reset the approvals of the latest version.
 */
export const useWorkflowDraft = (params: TDraftParams) => {
  const { initial, latest, defaultApproverId, defaultDueDate } = params;
  const [draft, setDraft] = useState<TWorkflowDraftStep[]>(initial);
  const [removeBlockedKey, setRemoveBlockedKey] = useState<string | undefined>(undefined);
  const newKeyCounter = useRef(0);

  const issues = useMemo(() => validateDraft(draft), [draft]);
  const resets = !!latest && latest.decisionCount > 0 && wouldResetApprovals(initial, draft);
  const changed = isDraftChanged(initial, draft);
  const restartAll = getRestartAllState(draft);

  const patch = (key: string, update: Partial<TWorkflowDraftStep>) =>
    setDraft((current) => current.map((step) => (step.key === key ? { ...step, ...update } : step)));

  const addStep = () => {
    newKeyCounter.current += 1;
    setDraft((current) => [
      ...current,
      newDraftStep(`new-${newKeyCounter.current}`, defaultApproverId, defaultDueDate),
    ]);
  };

  const removeStep = (key: string) => {
    if (getDependents(draft, key).length > 0) {
      // refused until the steps that wait for it no longer do
      setRemoveBlockedKey(key);
      return;
    }
    setRemoveBlockedKey(undefined);
    setDraft((current) => removeDraftStep(current, key));
  };

  const moveStep = (key: string, direction: -1 | 1) => setDraft((current) => moveDraftStep(current, key, direction));
  const setAllRestart = (restart: boolean) => setDraft((current) => setRestartAll(current, restart));

  return {
    draft,
    issues,
    resets,
    changed,
    restartAll,
    removeBlockedKey,
    patch,
    addStep,
    removeStep,
    moveStep,
    setAllRestart,
  };
};

type TSaveParams = {
  draft: TWorkflowDraftStep[];
  canSave: boolean;
  resets: boolean;
  onClose: () => void;
  onSave: (draft: TWorkflowDraftStep[]) => Promise<void>;
  getErrorMessage: (error: unknown) => string;
};

/** Saving the draft: a change that resets approvals asks first (`confirming`); a refused save keeps the dialog open. */
export const useWorkflowSave = (params: TSaveParams) => {
  const { draft, canSave, resets, onClose, onSave, getErrorMessage } = params;
  const [confirming, setConfirming] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | undefined>(undefined);

  const save = async () => {
    setIsSaving(true);
    setSaveError(undefined);
    try {
      await onSave(draft);
      onClose();
    } catch (error) {
      setSaveError(getErrorMessage(error));
      setConfirming(false);
    } finally {
      setIsSaving(false);
    }
  };

  const handleSubmit = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!canSave || isSaving) return;
    if (resets && !confirming) {
      setConfirming(true);
      return;
    }
    void save();
  };

  return { confirming, setConfirming, isSaving, saveError, handleSubmit };
};
