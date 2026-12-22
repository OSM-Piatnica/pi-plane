/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import Link from "next/link";
import { useState } from "react";
import { useTranslation } from "@plane/i18n";
import { AcceptanceDialogs } from "@/components/acceptance/acceptance-dialogs";
import { getApprovalErrorMessage } from "@/helpers/approval-error";
import { ApprovalsPageHeader } from "../page-header";
import { EditAcceptance } from "./edit-acceptance";
import { StepsColumn, VersionsColumn, ViewerColumn } from "./screen-columns";
import { useApprovalScreen } from "./use-approval-screen";

type TProps = { workspaceSlug: string; projectId: string; issueId: string; appHref: string };

/**
 * The full-screen Layout / Artwork page of one acceptance: the versions on the left, the file with its remarks in
 * the middle, the steps and what the person can do on the right. The behaviour is the acceptance panel's (C4): the
 * same hooks and parts, in another arrangement.
 */
export const ApprovalScreen = observer(function ApprovalScreen(props: TProps) {
  const { workspaceSlug, projectId, issueId, appHref } = props;
  const { t } = useTranslation();
  const screen = useApprovalScreen(workspaceSlug, projectId, issueId);
  const { approval, issue, projectIdentifier, dialogs, actions } = screen;
  const [isEditingItem, setIsEditingItem] = useState(false);
  const key = issue && projectIdentifier ? `${projectIdentifier}-${issue.sequence_id}` : "";
  const title = [key, issue?.name].filter(Boolean).join(" ") || t("approvals_app.detail.title");

  return (
    <>
      <ApprovalsPageHeader
        title={title}
        appHref={appHref}
        isRefreshing={screen.isLoading}
        onRefresh={() => void screen.refresh()}
        actions={
          screen.controls?.showConfigure ? (
            <EditAcceptance
              issue={issue}
              isOpen={isEditingItem}
              onOpen={() => setIsEditingItem(true)}
              onClose={() => setIsEditingItem(false)}
              onSaved={() => void screen.refresh()}
            />
          ) : undefined
        }
      />
      {!approval ? (
        <div className="mx-auto flex max-w-xl flex-col gap-2 p-6">
          <h1 className="text-h5-medium text-primary">
            {screen.error ? t("approvals_app.detail.unavailable_title") : t("loading")}
          </h1>
          {screen.error ? (
            <>
              <p className="text-13 text-tertiary">
                {getApprovalErrorMessage(screen.error, t("approvals_app.detail.unavailable_description"), t)}
              </p>
              <Link href={appHref} className="text-13 text-accent-primary hover:underline">
                {t("approvals_app.detail.back")}
              </Link>
            </>
          ) : null}
        </div>
      ) : (
        <div
          className="grid min-h-0 flex-1 grid-cols-1 overflow-y-auto lg:grid-cols-[16rem_minmax(0,1fr)_22rem] lg:grid-rows-1 lg:overflow-hidden xl:grid-cols-[18rem_minmax(0,1fr)_22rem]"
          data-testid="approval-screen"
        >
          <VersionsColumn screen={screen} />
          <ViewerColumn screen={screen} workspaceSlug={workspaceSlug} projectId={projectId} />
          <StepsColumn
            screen={screen}
            approval={approval}
            workspaceSlug={workspaceSlug}
            projectId={projectId}
            issueId={issueId}
          />
          <AcceptanceDialogs
            workspaceSlug={workspaceSlug}
            projectId={projectId}
            issueId={issueId}
            approval={approval}
            initialDraft={screen.initialDraft}
            myAvailable={screen.myAvailable}
            busyStepId={actions.busyStepId}
            isEditing={dialogs.isEditing}
            isChoosing={dialogs.isChoosing}
            isRequesting={dialogs.isRequesting}
            delegatingStep={approval.steps.find((step) => step.id === dialogs.delegatingStepId)}
            openRemarks={screen.countOpenRemarks}
            onCloseEditor={() => dialogs.setIsEditing(false)}
            onCloseChoosing={() => dialogs.setIsChoosing(false)}
            onCloseRequesting={() => dialogs.setIsRequesting(false)}
            onCloseDelegating={() => dialogs.setDelegatingStepId(undefined)}
            onSaveWorkflow={actions.saveWorkflow}
            onApprove={(stepId) => void actions.approve(stepId)}
            onSubmitCorrections={actions.requestCorrections}
          />
        </div>
      )}
    </>
  );
});
