/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
// plane imports
import { useTranslation } from "@plane/i18n";
import type { TApproval, TApprovalStep } from "@plane/types";
import type { TWorkflowDraftStep } from "@plane/utils";
// helpers
import { getApprovalErrorMessage } from "@/helpers/approval-error";
// hooks
import { useUser } from "@/hooks/store/user";
// local imports
import { ChooseApprovalDialog } from "./choose-approval-dialog";
import { CorrectionsDialog } from "./corrections-dialog";
import { DelegateStepDialog } from "./delegate-step-dialog";
import { WorkflowEditorDialog } from "./workflow-editor-dialog";

type TProps = {
  workspaceSlug: string;
  projectId: string;
  issueId: string;
  approval: TApproval;
  initialDraft: TWorkflowDraftStep[];
  myAvailable: TApprovalStep[];
  busyStepId: string | undefined;
  isEditing: boolean;
  isChoosing: boolean;
  isRequesting: boolean;
  /** The step being handed to someone else (C8a). */
  delegatingStep: TApprovalStep | undefined;
  /** The open remarks of the latest version; read when the corrections dialog renders. */
  openRemarks: () => number;
  onCloseEditor: () => void;
  onCloseChoosing: () => void;
  onCloseRequesting: () => void;
  onCloseDelegating: () => void;
  onSaveWorkflow: (draft: TWorkflowDraftStep[]) => Promise<void>;
  onApprove: (stepId: string) => void;
  onSubmitCorrections: (comment: string) => Promise<void>;
};

/** The dialogs of the acceptance panel: the workflow editor, "Choose approval" and "Request corrections". */
export const AcceptanceDialogs = observer(function AcceptanceDialogs(props: TProps) {
  const {
    workspaceSlug,
    projectId,
    issueId,
    approval,
    initialDraft,
    myAvailable,
    busyStepId,
    isEditing,
    isChoosing,
    isRequesting,
    delegatingStep,
    openRemarks,
    onCloseEditor,
    onCloseChoosing,
    onCloseRequesting,
    onCloseDelegating,
    onSaveWorkflow,
    onApprove,
    onSubmitCorrections,
  } = props;
  const { t } = useTranslation();
  const { data: currentUser } = useUser();
  const latestNumber = approval.current_version ?? undefined;
  return (
    <>
      {isEditing && (
        <WorkflowEditorDialog
          workspaceSlug={workspaceSlug}
          projectId={projectId}
          issueId={issueId}
          initial={initialDraft}
          latest={
            approval.latest_version && approval.current_version
              ? { number: approval.current_version, decisionCount: approval.latest_version.decision_count }
              : null
          }
          defaultApproverId={currentUser?.id ?? ""}
          defaultDueDate=""
          onClose={onCloseEditor}
          onSave={onSaveWorkflow}
          getErrorMessage={(error) => getApprovalErrorMessage(error, t("approval.toasts.workflow_failed"), t)}
        />
      )}
      {isChoosing && (
        <ChooseApprovalDialog
          steps={myAvailable}
          busyStepId={busyStepId}
          onClose={onCloseChoosing}
          onApprove={onApprove}
        />
      )}
      {isRequesting && latestNumber && (
        <CorrectionsDialog
          version={latestNumber}
          openRemarks={openRemarks()}
          onClose={onCloseRequesting}
          onSubmit={onSubmitCorrections}
        />
      )}
      {delegatingStep && (
        <DelegateStepDialog
          workspaceSlug={workspaceSlug}
          projectId={projectId}
          issueId={issueId}
          step={delegatingStep}
          onClose={onCloseDelegating}
        />
      )}
    </>
  );
});
