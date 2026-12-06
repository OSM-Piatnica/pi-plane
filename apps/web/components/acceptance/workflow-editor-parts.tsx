/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { Button } from "@makeplane/propel/components/button";
import { Checkbox } from "@makeplane/propel/components/checkbox";
import { Field } from "@makeplane/propel/components/field";
import { Input, InputGroup } from "@makeplane/propel/components/input";
import { Switch } from "@makeplane/propel/components/switch";
import { Select } from "@plane/blocks/select";
import { useTranslation } from "@plane/i18n";
import type { EStartOfTheWeek, TApproverSuggestion, TApprovalUnlockMode } from "@plane/types";
import {
  getDate,
  getDependents,
  getUnlockModeChange,
  getVisibleSuggestions,
  renderFormattedPayloadDate,
  toggleDependency,
} from "@plane/utils";
import type { TWorkflowDraftStep, TWorkflowIssue } from "@plane/utils";
// local imports
import { ApproverSuggestions } from "./approver-suggestions";
import type { TUnlockOption } from "./use-workflow-editor";
// components
import { DateSelect } from "@/components/dropdowns/date-select";
import { MemberSelect } from "@/components/dropdowns/member/member-select";

type TPatch = (key: string, update: Partial<TWorkflowDraftStep>) => void;

type TStepCardProps = {
  step: TWorkflowDraftStep;
  index: number;
  draft: TWorkflowDraftStep[];
  stepIssues: TWorkflowIssue[];
  removeBlocked: boolean;
  memberIds: string[];
  /** People suggested from the RACI approver departments (C8a); one click fills the approver. */
  suggestions: TApproverSuggestion[];
  unlockOptions: TUnlockOption[];
  startOfTheWeek: EStartOfTheWeek;
  issueText: (issue: TWorkflowIssue) => string;
  patch: TPatch;
  onMove: (key: string, direction: -1 | 1) => void;
  onRemove: (key: string) => void;
};

/** One step of the draft: its order, name, approver, due date, unlock rule, prerequisites, restart switch and mistakes. */
export const WorkflowStepCard = (props: TStepCardProps) => {
  const {
    step,
    index,
    draft,
    stepIssues,
    removeBlocked,
    memberIds,
    suggestions,
    unlockOptions,
    startOfTheWeek,
    issueText,
    patch,
    onMove,
    onRemove,
  } = props;
  const { t } = useTranslation();
  return (
    <li className="space-y-3 rounded-md border border-subtle p-3" data-testid="workflow-step">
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
            onClick={() => onMove(step.key, -1)}
          />
          <Button
            variant="tertiary"
            size="sm"
            stretch="auto"
            label="↓"
            aria-label={t("approval.editor.move_down", { number: index + 1 })}
            disabled={index === draft.length - 1}
            onClick={() => onMove(step.key, 1)}
          />
          <Button
            variant="danger-outline"
            size="sm"
            stretch="auto"
            label={t("remove")}
            aria-label={t("approval.editor.remove_step", { number: index + 1 })}
            disabled={draft.length === 1}
            onClick={() => onRemove(step.key)}
          />
        </div>
      </div>
      {removeBlocked && (
        <p className="text-12 text-danger-primary" role="alert">
          {t("approval.editor.remove_blocked", {
            steps: getDependents(draft, step.key)
              .map((dependent) => dependent.name || t("approval.editor.unnamed_step"))
              .join(", "),
          })}
        </p>
      )}

      <WorkflowStepFields
        step={step}
        memberIds={memberIds}
        suggestions={suggestions}
        unlockOptions={unlockOptions}
        startOfTheWeek={startOfTheWeek}
        patch={patch}
      />

      {step.mode === "custom" && (
        <WorkflowPrerequisites
          step={step}
          index={index}
          others={draft.filter((other) => other.key !== step.key)}
          patch={patch}
        />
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
};

type TFieldsProps = {
  step: TWorkflowDraftStep;
  memberIds: string[];
  suggestions: TApproverSuggestion[];
  unlockOptions: TUnlockOption[];
  startOfTheWeek: EStartOfTheWeek;
  patch: TPatch;
};

const WorkflowStepFields = (props: TFieldsProps) => {
  const { step, memberIds, suggestions, unlockOptions, startOfTheWeek, patch } = props;
  const { t } = useTranslation();
  const selectedUnlock = unlockOptions.find((option) => option.value === step.mode) ?? null;
  return (
    <div className="grid gap-3 sm:grid-cols-2">
      <div className="sm:col-span-2">
        <label htmlFor={`workflow-name-${step.key}`} className="mb-1.5 block text-13 font-medium text-secondary">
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
        <span className="mb-1.5 block text-13 font-medium text-secondary">{t("approval.editor.approver")}</span>
        <MemberSelect
          value={step.approverId || null}
          onChange={(id) => patch(step.key, { approverId: id })}
          memberIds={memberIds}
          variant="select-md"
          placeholder={t("approval.editor.approver_placeholder")}
          className="w-full"
        />
        <ApproverSuggestions
          people={getVisibleSuggestions(suggestions, step.approverId)}
          onPick={(id) => patch(step.key, { approverId: id })}
        />
      </div>
      <div>
        <span className="mb-1.5 block text-13 font-medium text-secondary">{t("due_date")}</span>
        <DateSelect
          value={getDate(step.dueDate) ?? null}
          onChange={(date) => patch(step.key, { dueDate: renderFormattedPayloadDate(date) ?? "" })}
          variant="select-md"
          placeholder={t("approval.editor.no_due_date")}
          weekStartsOn={startOfTheWeek}
          clearable
          className="w-full"
        />
      </div>
      <div className="sm:col-span-2">
        <span className="mb-1.5 block text-13 font-medium text-secondary">{t("approval.editor.unlock")}</span>
        <Select<TUnlockOption>
          getValues={() => unlockOptions}
          value={selectedUnlock}
          onChange={(value) => patch(step.key, getUnlockModeChange(step, value as TApprovalUnlockMode))}
          getOptionValue={(option) => option.value}
          getOptionLabel={(option) => option.label}
          showSearch={false}
          pinSelected={false}
          contentSizing="anchor"
        >
          <Select.Trigger<TUnlockOption> variant="select-md" className="w-full">
            {(options) => <span className="min-w-0 grow truncate text-left">{options[0]?.label}</span>}
          </Select.Trigger>
        </Select>
      </div>
    </div>
  );
};

type TPrerequisitesProps = {
  step: TWorkflowDraftStep;
  index: number;
  others: TWorkflowDraftStep[];
  patch: TPatch;
};

/** The steps a custom-rule step waits for: a checkbox per other step. */
const WorkflowPrerequisites = (props: TPrerequisitesProps) => {
  const { step, index, others, patch } = props;
  const { t } = useTranslation();
  const selected = new Set(step.dependsOn);
  return (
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
            checked={selected.has(other.key)}
            onCheckedChange={(checked) =>
              patch(step.key, { dependsOn: toggleDependency(step.dependsOn, other.key, checked) })
            }
            label={other.name || t("approval.editor.unnamed_step")}
          />
        ))
      )}
    </fieldset>
  );
};

type TResetWarningProps = { latest: { number: number; decisionCount: number } | null };

/** Shown instead of the steps when a change resets the approvals and the person has to confirm it. */
export const WorkflowResetWarning = (props: TResetWarningProps) => {
  const { latest } = props;
  const { t } = useTranslation();
  return (
    <div className="space-y-2" role="alert" data-testid="workflow-reset-warning">
      <p className="text-body-sm-medium text-primary">
        {t("approval.editor.reset_title", { number: latest?.number ?? "" })}
      </p>
      <p className="text-13 text-secondary">
        {t("approval.editor.reset_description", { count: latest?.decisionCount ?? 0 })}
      </p>
    </div>
  );
};

type TNoticesProps = {
  issues: TWorkflowIssue[];
  issueText: (issue: TWorkflowIssue) => string;
  resets: boolean;
  latest: { number: number; decisionCount: number } | null;
  saveError: string | undefined;
};

/** Under the steps: mistakes that belong to no step, the reset notice, the general notice and a refused save. */
export const WorkflowNotices = (props: TNoticesProps) => {
  const { issues, issueText, resets, latest, saveError } = props;
  const { t } = useTranslation();
  const generalIssues = issues.filter((issue) => !issue.stepKey);
  return (
    <>
      {generalIssues.length > 0 && (
        <p className="text-12 text-danger-primary" role="alert">
          {generalIssues.map(issueText).join(" ")}
        </p>
      )}
      {resets && (
        <p className="rounded-md bg-warning-subtle p-3 text-13 text-secondary" data-testid="workflow-reset-notice">
          {t("approval.editor.reset_notice", { number: latest?.number ?? "" })}
        </p>
      )}
      <p className="text-12 text-tertiary">{t("approval.editor.notice")}</p>
      {saveError && (
        <p className="text-13 text-danger-primary" role="alert" data-testid="workflow-save-error">
          {saveError}
        </p>
      )}
    </>
  );
};

type TRestartAllProps = {
  state: "all" | "none" | "some";
  onChange: (restart: boolean) => void;
};

export const WorkflowRestartAll = (props: TRestartAllProps) => {
  const { state, onChange } = props;
  const { t } = useTranslation();
  return (
    <div className="flex items-center justify-between gap-3 rounded-md bg-layer-1 p-3">
      <div className="min-w-0">
        <p className="text-body-sm-medium text-primary">{t("approval.editor.restart_all")}</p>
        <p className="text-12 text-tertiary">{t("approval.editor.restart_all_hint")}</p>
      </div>
      <Checkbox
        checked={state === "all"}
        indeterminate={state === "some"}
        onCheckedChange={onChange}
        aria-label={t("approval.editor.restart_all")}
      />
    </div>
  );
};
