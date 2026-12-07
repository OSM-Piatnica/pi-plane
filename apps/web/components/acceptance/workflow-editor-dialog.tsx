/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import useSWR from "swr";
// plane imports
import { Button } from "@makeplane/propel/components/button";
import {
  Dialog,
  DialogActions,
  DialogBody,
  DialogContent,
  DialogHeader,
  DialogHeading,
  DialogMain,
  DialogTitle,
} from "@makeplane/propel/components/dialog";
import { useTranslation } from "@plane/i18n";
import { MAX_WORKFLOW_STEPS } from "@plane/utils";
import type { TWorkflowDraftStep, TWorkflowIssue } from "@plane/utils";
// hooks
import { useMember } from "@/hooks/store/use-member";
import { useStartOfTheWeek } from "@/hooks/use-start-of-the-week";
// local imports
import { useApproverSuggestions } from "./use-approver-suggestions";
import { UNLOCK_MODES, useWorkflowDraft, useWorkflowSave } from "./use-workflow-editor";
import type { TUnlockOption } from "./use-workflow-editor";
import { WorkflowNotices, WorkflowResetWarning, WorkflowRestartAll, WorkflowStepCard } from "./workflow-editor-parts";

type TProps = {
  workspaceSlug: string;
  projectId: string;
  /** The acceptance's work item, for the approvers suggested from RACI (C8a). */
  issueId: string;
  /** The workflow as it is saved. */
  initial: TWorkflowDraftStep[];
  /** The version whose approvals a change can reset, and how many decisions it holds; none before the first version. */
  latest: { number: number; decisionCount: number } | null;
  /** The approver of a step added here, and its due date. */
  defaultApproverId: string;
  defaultDueDate: string;
  onClose: () => void;
  /** Resolves when the workflow was saved; a rejection (the error is reported by the caller) keeps the dialog open. */
  onSave: (draft: TWorkflowDraftStep[]) => Promise<void>;
  /** Says what went wrong with a save, for the message under the steps. */
  getErrorMessage: (error: unknown) => string;
};

/**
 * "Configure workflow": the steps of an acceptance, their order, names, approvers, due dates, unlock rules and
 * restart switches. Mistakes the server would refuse (a cycle, a missing prerequisite, a step without a name) are
 * shown at the step before saving, and a change that resets the approvals of the latest version asks first. Render it
 * only while it is open: it starts from `initial` each time.
 */
export const WorkflowEditorDialog = observer(function WorkflowEditorDialog(props: TProps) {
  const {
    workspaceSlug,
    projectId,
    issueId,
    initial,
    latest,
    defaultApproverId,
    defaultDueDate,
    onClose,
    onSave,
    getErrorMessage,
  } = props;
  const { t } = useTranslation();
  const startOfTheWeek = useStartOfTheWeek();
  const {
    project: { getProjectMemberIds, fetchProjectMembers },
  } = useMember();
  const {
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
  } = useWorkflowDraft({ initial, latest, defaultApproverId, defaultDueDate });
  const canSave = issues.length === 0 && changed;
  const { confirming, setConfirming, isSaving, saveError, handleSubmit } = useWorkflowSave({
    draft,
    canSave,
    resets,
    onClose,
    onSave,
    getErrorMessage,
  });

  // approvers are members of the project, guests included (decision 3 of the roadmap)
  useSWR(`ACCEPTANCE_MEMBERS_${workspaceSlug}_${projectId}`, () => fetchProjectMembers(workspaceSlug, projectId), {
    revalidateOnFocus: false,
  });
  const memberIds = getProjectMemberIds(projectId, true) ?? [];
  const suggestions = useApproverSuggestions(workspaceSlug, projectId, issueId);

  const issueText = (issue: TWorkflowIssue) => t(`approval.editor.issues.${issue.code}`);
  const unlockOptions: TUnlockOption[] = UNLOCK_MODES.map((value) => ({
    value,
    label: t(`approval.editor.unlock_${value}`),
  }));

  return (
    <Dialog
      open
      onOpenChange={(open) => {
        if (!open && !isSaving) onClose();
      }}
    >
      <DialogContent size="xl">
        <form onSubmit={handleSubmit} className="flex min-h-0 flex-1 flex-col">
          <DialogMain>
            <DialogHeader>
              <DialogHeading>
                <DialogTitle>{t("approval.editor.title")}</DialogTitle>
              </DialogHeading>
            </DialogHeader>
            <DialogBody tabIndex={0}>
              {confirming ? (
                <WorkflowResetWarning latest={latest} />
              ) : (
                <div className="space-y-4">
                  <p className="text-13 text-secondary">{t("approval.editor.description")}</p>
                  <WorkflowRestartAll state={restartAll} onChange={setAllRestart} />
                  <ol className="space-y-3">
                    {draft.map((step, index) => (
                      <WorkflowStepCard
                        key={step.key}
                        step={step}
                        index={index}
                        draft={draft}
                        stepIssues={issues.filter((issue) => issue.stepKey === step.key)}
                        removeBlocked={removeBlockedKey === step.key}
                        memberIds={memberIds}
                        suggestions={suggestions}
                        unlockOptions={unlockOptions}
                        startOfTheWeek={startOfTheWeek}
                        issueText={issueText}
                        patch={patch}
                        onMove={moveStep}
                        onRemove={removeStep}
                      />
                    ))}
                  </ol>

                  <div className="flex items-center justify-between gap-3">
                    <Button
                      variant="secondary"
                      size="md"
                      stretch="auto"
                      label={t("approval.editor.add_step")}
                      disabled={draft.length >= MAX_WORKFLOW_STEPS}
                      onClick={addStep}
                    />
                  </div>

                  <WorkflowNotices
                    issues={issues}
                    issueText={issueText}
                    resets={resets}
                    latest={latest}
                    saveError={saveError}
                  />
                </div>
              )}
            </DialogBody>
          </DialogMain>
          <DialogActions>
            <Button
              variant="secondary"
              size="md"
              stretch="auto"
              onClick={confirming ? () => setConfirming(false) : onClose}
              disabled={isSaving}
              label={confirming ? t("approval.editor.back") : t("cancel")}
            />
            <Button
              variant={confirming ? "danger" : "primary"}
              size="md"
              stretch="auto"
              type="submit"
              loading={isSaving}
              disabled={!canSave}
              label={confirming ? t("approval.editor.save_and_reset") : t("save")}
            />
          </DialogActions>
        </form>
      </DialogContent>
    </Dialog>
  );
});
