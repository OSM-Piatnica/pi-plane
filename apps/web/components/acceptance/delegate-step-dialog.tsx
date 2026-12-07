/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import { observer } from "mobx-react";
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
import type { TApprovalStep } from "@plane/types";
// components
import { MemberSelect } from "@/components/dropdowns/member/member-select";
// hooks
import { useMember } from "@/hooks/store/use-member";
// local imports
import { useDelegateStep } from "./use-delegate-step";

type TProps = {
  workspaceSlug: string;
  projectId: string;
  issueId: string;
  step: TApprovalStep;
  onClose: () => void;
};

/**
 * "Delegate": hand a step to someone else (roadmap step C8a). The picker offers the people the server says the person
 * may hand it to: the approver's department, or any member of the project for a project admin. Render it only while
 * it is open.
 */
export const DelegateStepDialog = observer(function DelegateStepDialog(props: TProps) {
  const { workspaceSlug, projectId, issueId, step, onClose } = props;
  const { t } = useTranslation();
  const { getUserDetails } = useMember();
  const [selected, setSelected] = useState<string | null>(null);
  const { candidates, loadErrorText, isSaving, error, delegate } = useDelegateStep({
    workspaceSlug,
    projectId,
    issueId,
    stepId: step.id,
    onDone: onClose,
  });
  const approverName = step.approver_id ? (getUserDetails(step.approver_id)?.display_name ?? "") : "";
  const isEmpty = candidates !== undefined && candidates.length === 0;

  return (
    <Dialog
      open
      onOpenChange={(open) => {
        if (!open && !isSaving) onClose();
      }}
    >
      <DialogContent size="md">
        <form
          className="flex min-h-0 flex-1 flex-col"
          onSubmit={(event) => {
            event.preventDefault();
            if (selected && !isSaving) void delegate(selected);
          }}
        >
          <DialogMain>
            <DialogHeader>
              <DialogHeading>
                <DialogTitle>{t("approval.delegate.title")}</DialogTitle>
              </DialogHeading>
            </DialogHeader>
            <DialogBody tabIndex={0}>
              <div className="space-y-3">
                <p className="text-13 text-secondary">
                  {t("approval.delegate.description", { step: step.name, approver: approverName })}
                </p>
                {loadErrorText && (
                  <p role="alert" className="text-13 text-danger-primary">
                    {loadErrorText}
                  </p>
                )}
                {candidates === undefined && !loadErrorText && <p className="text-13 text-tertiary">{t("loading")}</p>}
                {isEmpty && (
                  <p className="text-13 text-secondary" data-testid="delegate-none">
                    {t("approval.delegate.none")}
                  </p>
                )}
                {candidates && candidates.length > 0 && (
                  <div>
                    <span className="mb-1.5 block text-13 font-medium text-secondary">
                      {t("approval.delegate.label")}
                    </span>
                    <MemberSelect
                      value={selected}
                      onChange={setSelected}
                      memberIds={candidates.map((candidate) => candidate.id)}
                      variant="select-md"
                      placeholder={t("approval.delegate.placeholder")}
                      className="w-full"
                    />
                  </div>
                )}
                {error && (
                  <p role="alert" className="text-13 text-danger-primary" data-testid="delegate-error">
                    {error}
                  </p>
                )}
              </div>
            </DialogBody>
          </DialogMain>
          <DialogActions>
            <Button
              variant="secondary"
              size="md"
              stretch="auto"
              onClick={onClose}
              disabled={isSaving}
              label={t("cancel")}
            />
            <Button
              variant="primary"
              size="md"
              stretch="auto"
              type="submit"
              loading={isSaving}
              disabled={!selected}
              label={t("approval.delegate.submit")}
            />
          </DialogActions>
        </form>
      </DialogContent>
    </Dialog>
  );
});
