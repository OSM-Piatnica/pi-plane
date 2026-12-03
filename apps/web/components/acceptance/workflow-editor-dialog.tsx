/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useMemo, useRef, useState } from "react";
import { observer } from "mobx-react";
import useSWR from "swr";
// plane imports
import { Button } from "@makeplane/propel/components/button";
import { Checkbox } from "@makeplane/propel/components/checkbox";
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
import { Field } from "@makeplane/propel/components/field";
import { Input, InputGroup } from "@makeplane/propel/components/input";
import { Switch } from "@makeplane/propel/components/switch";
import { Select } from "@plane/blocks/select";
import { useTranslation } from "@plane/i18n";
import type { TApprovalUnlockMode } from "@plane/types";
import {
  MAX_WORKFLOW_STEPS,
  getDate,
  getDependents,
  getRestartAllState,
  isDraftChanged,
  moveDraftStep,
  newDraftStep,
  removeDraftStep,
  renderFormattedPayloadDate,
  setRestartAll,
  validateDraft,
  wouldResetApprovals,
} from "@plane/utils";
import type { TWorkflowDraftStep, TWorkflowIssue } from "@plane/utils";
// components
import { DateSelect } from "@/components/dropdowns/date-select";
import { MemberSelect } from "@/components/dropdowns/member/member-select";
// hooks
import { useMember } from "@/hooks/store/use-member";
import { useStartOfTheWeek } from "@/hooks/use-start-of-the-week";

const UNLOCK_MODES: TApprovalUnlockMode[] = ["sequential", "custom", "always"];

type TProps = {
  workspaceSlug: string;
  projectId: string;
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

type TUnlockOption = { value: TApprovalUnlockMode; label: string };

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
  const [draft, setDraft] = useState<TWorkflowDraftStep[]>(initial);
  const [confirming, setConfirming] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | undefined>(undefined);
  const [removeBlockedKey, setRemoveBlockedKey] = useState<string | undefined>(undefined);
  const newKeyCounter = useRef(0);

  // approvers are members of the project, guests included (decision 3 of the roadmap)
  useSWR(`ACCEPTANCE_MEMBERS_${workspaceSlug}_${projectId}`, () => fetchProjectMembers(workspaceSlug, projectId), {
    revalidateOnFocus: false,
  });
  const memberIds = getProjectMemberIds(projectId, true) ?? [];

  const issues = useMemo(() => validateDraft(draft), [draft]);
  const issuesOf = (key: string) => issues.filter((issue) => issue.stepKey === key);
  const issueText = (issue: TWorkflowIssue) => t(`approval.editor.issues.${issue.code}`);
  const resets = !!latest && latest.decisionCount > 0 && wouldResetApprovals(initial, draft);
  const changed = isDraftChanged(initial, draft);
  const restartAll = getRestartAllState(draft);

  const unlockOptions: TUnlockOption[] = UNLOCK_MODES.map((value) => ({
    value,
    label: t(`approval.editor.unlock_${value}`),
  }));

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
    if (issues.length > 0 || !changed || isSaving) return;
    if (resets && !confirming) {
      setConfirming(true);
      return;
    }
    void save();
  };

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
                <div className="space-y-2" role="alert" data-testid="workflow-reset-warning">
                  <p className="text-body-sm-medium text-primary">
                    {t("approval.editor.reset_title", { number: latest?.number ?? "" })}
                  </p>
                  <p className="text-13 text-secondary">
                    {t("approval.editor.reset_description", { count: latest?.decisionCount ?? 0 })}
                  </p>
                </div>
              ) : (
                <div className="space-y-4">
                  <p className="text-13 text-secondary">{t("approval.editor.description")}</p>

                  <div className="flex items-center justify-between gap-3 rounded-md bg-layer-1 p-3">
                    <div className="min-w-0">
                      <p className="text-body-sm-medium text-primary">{t("approval.editor.restart_all")}</p>
                      <p className="text-12 text-tertiary">{t("approval.editor.restart_all_hint")}</p>
                    </div>
                    <Checkbox
                      checked={restartAll === "all"}
                      indeterminate={restartAll === "some"}
                      onCheckedChange={(checked) => setDraft((current) => setRestartAll(current, checked))}
                      aria-label={t("approval.editor.restart_all")}
                    />
                  </div>

                  <ol className="space-y-3">
                    {draft.map((step, index) => {
                      const others = draft.filter((other) => other.key !== step.key);
                      const stepIssues = issuesOf(step.key);
                      const selectedUnlock = unlockOptions.find((option) => option.value === step.mode) ?? null;
                      return (
                        <li
                          key={step.key}
                          className="space-y-3 rounded-md border border-subtle p-3"
                          data-testid="workflow-step"
                        >
                          <div className="flex items-center justify-between gap-2">
                            <strong className="text-body-sm-medium text-primary">
                              {t("approval.editor.step_number", { number: index + 1 })}
                            </strong>
                            <div className="flex items-center gap-1">
                              <Button
                                variant="tertiary"
                                size="sm"
                                stretch="auto"
                                label="↑"
                                aria-label={t("approval.editor.move_up", { number: index + 1 })}
                                disabled={index === 0}
                                onClick={() => setDraft((current) => moveDraftStep(current, step.key, -1))}
                              />
                              <Button
                                variant="tertiary"
                                size="sm"
                                stretch="auto"
                                label="↓"
                                aria-label={t("approval.editor.move_down", { number: index + 1 })}
                                disabled={index === draft.length - 1}
                                onClick={() => setDraft((current) => moveDraftStep(current, step.key, 1))}
                              />
                              <Button
                                variant="danger-outline"
                                size="sm"
                                stretch="auto"
                                label={t("remove")}
                                aria-label={t("approval.editor.remove_step", { number: index + 1 })}
                                disabled={draft.length === 1}
                                onClick={() => removeStep(step.key)}
                              />
                            </div>
                          </div>
                          {removeBlockedKey === step.key && (
                            <p className="text-12 text-danger-primary" role="alert">
                              {t("approval.editor.remove_blocked", {
                                steps: getDependents(draft, step.key)
                                  .map((dependent) => dependent.name || t("approval.editor.unnamed_step"))
                                  .join(", "),
                              })}
                            </p>
                          )}

                          <div className="grid gap-3 sm:grid-cols-2">
                            <div className="sm:col-span-2">
                              <label
                                htmlFor={`workflow-name-${step.key}`}
                                className="mb-1.5 block text-13 font-medium text-secondary"
                              >
                                {t("approval.editor.name")}
                              </label>
                              <Field name={`workflow-name-${step.key}`} invalid={!step.name.trim()}>
                                <InputGroup size="lg">
                                  <Input
                                    size="lg"
                                    id={`workflow-name-${step.key}`}
                                    type="text"
                                    value={step.name}
                                    maxLength={255}
                                    placeholder={t("approval.editor.name_placeholder")}
                                    onChange={(event) => patch(step.key, { name: event.target.value })}
                                  />
                                </InputGroup>
                              </Field>
                            </div>
                            <div>
                              <span className="mb-1.5 block text-13 font-medium text-secondary">
                                {t("approval.editor.approver")}
                              </span>
                              <MemberSelect
                                value={step.approverId || null}
                                onChange={(id) => patch(step.key, { approverId: id })}
                                memberIds={memberIds}
                                variant="select-md"
                                placeholder={t("approval.editor.approver_placeholder")}
                                className="w-full"
                              />
                            </div>
                            <div>
                              <span className="mb-1.5 block text-13 font-medium text-secondary">{t("due_date")}</span>
                              <DateSelect
                                value={getDate(step.dueDate) ?? null}
                                onChange={(date) =>
                                  patch(step.key, { dueDate: renderFormattedPayloadDate(date) ?? "" })
                                }
                                variant="select-md"
                                placeholder={t("approval.editor.no_due_date")}
                                weekStartsOn={startOfTheWeek}
                                clearable
                                className="w-full"
                              />
                            </div>
                            <div className="sm:col-span-2">
                              <span className="mb-1.5 block text-13 font-medium text-secondary">
                                {t("approval.editor.unlock")}
                              </span>
                              <Select<TUnlockOption>
                                getValues={() => unlockOptions}
                                value={selectedUnlock}
                                onChange={(value) =>
                                  patch(step.key, {
                                    mode: value as TApprovalUnlockMode,
                                    dependsOn: value === "custom" ? step.dependsOn : [],
                                  })
                                }
                                getOptionValue={(option) => option.value}
                                getOptionLabel={(option) => option.label}
                                showSearch={false}
                                pinSelected={false}
                                contentSizing="anchor"
                              >
                                <Select.Trigger<TUnlockOption> variant="select-md" className="w-full">
                                  {(options) => (
                                    <span className="min-w-0 grow truncate text-left">{options[0]?.label}</span>
                                  )}
                                </Select.Trigger>
                              </Select>
                            </div>
                          </div>

                          {step.mode === "custom" && (
                            <fieldset className="space-y-1.5 rounded-md bg-layer-1 p-3">
                              <legend className="text-13 font-medium text-secondary">
                                {t("approval.editor.prerequisites", { number: index + 1 })}
                              </legend>
                              <p className="text-12 text-tertiary">{t("approval.editor.prerequisites_hint")}</p>
                              {others.length === 0 ? (
                                <p className="text-12 text-tertiary">{t("approval.editor.no_other_steps")}</p>
                              ) : (
                                others.map((other) => (
                                  <Checkbox
                                    key={other.key}
                                    checked={step.dependsOn.includes(other.key)}
                                    onCheckedChange={(checked) =>
                                      patch(step.key, {
                                        dependsOn: checked
                                          ? [...step.dependsOn, other.key]
                                          : step.dependsOn.filter((key) => key !== other.key),
                                      })
                                    }
                                    label={other.name || t("approval.editor.unnamed_step")}
                                  />
                                ))
                              )}
                            </fieldset>
                          )}

                          <div className="flex items-center justify-between gap-3">
                            <span className="text-13 text-secondary">{t("approval.editor.restart_step")}</span>
                            <Switch
                              size="sm"
                              checked={step.restart}
                              onCheckedChange={(checked) => patch(step.key, { restart: checked })}
                              aria-label={t("approval.editor.restart_step_aria", { number: index + 1 })}
                            />
                          </div>

                          {stepIssues.map((issue) => (
                            <p key={issue.code} className="text-12 text-danger-primary" role="alert">
                              {issueText(issue)}
                            </p>
                          ))}
                        </li>
                      );
                    })}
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

                  {issues.some((issue) => !issue.stepKey) && (
                    <p className="text-12 text-danger-primary" role="alert">
                      {issues
                        .filter((issue) => !issue.stepKey)
                        .map(issueText)
                        .join(" ")}
                    </p>
                  )}
                  {resets && (
                    <p
                      className="rounded-md bg-warning-subtle p-3 text-13 text-secondary"
                      data-testid="workflow-reset-notice"
                    >
                      {t("approval.editor.reset_notice", { number: latest?.number ?? "" })}
                    </p>
                  )}
                  <p className="text-12 text-tertiary">{t("approval.editor.notice")}</p>
                  {saveError && (
                    <p className="text-13 text-danger-primary" role="alert" data-testid="workflow-save-error">
                      {saveError}
                    </p>
                  )}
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
              disabled={issues.length > 0 || !changed}
              label={confirming ? t("approval.editor.save_and_reset") : t("save")}
            />
          </DialogActions>
        </form>
      </DialogContent>
    </Dialog>
  );
});
