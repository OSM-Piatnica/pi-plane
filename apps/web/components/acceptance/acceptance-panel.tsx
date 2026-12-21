/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import { observer } from "mobx-react";
// plane imports
import { Tab, Tabs, TabsList, TabsPanel } from "@makeplane/propel/components/tabs";
import { EUserPermissions, EUserPermissionsLevel } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import {
  buildVersionRows,
  draftFromSteps,
  getAcceptanceControls,
  getApprovedStepCount,
  getCompareList,
  getMyAvailableSteps,
  getPanelStepRows,
  getRemarkTarget,
} from "@plane/utils";
import type { TApprovalVersionRow } from "@plane/utils";
// components
import { openRemarkCount } from "@/components/document-annotations";
// helpers
import { getApprovalErrorMessage } from "@/helpers/approval-error";
// hooks
import { useDocumentAnnotation } from "@/hooks/store/use-document-annotation";
import { useUserPermissions } from "@/hooks/store/user";
// local imports
import { AcceptanceHistory } from "./acceptance-history";
import {
  AcceptanceActionBar,
  AcceptanceHeader,
  AcceptanceStepsSection,
  AcceptanceVersionsSection,
  AcceptanceViewer,
  ApprovalBanner,
} from "./acceptance-panel-parts";
import { AcceptanceDialogs } from "./acceptance-dialogs";
import { CorrectionAnswersSection } from "./correction-answers-section";
import { useAcceptance, useIsApprovalWorkItem } from "./use-acceptance";
import { useAcceptanceActions } from "./use-acceptance-actions";
import { useAcceptanceVersions, useVersionSource } from "./use-acceptance-versions";

type TProps = {
  workspaceSlug: string;
  projectId: string;
  issueId: string;
  /** The work item is archived or the person cannot edit it: nothing on the panel changes anything. */
  disabled?: boolean;
};

/**
 * The acceptance on a work item of kind approval (roadmap step C4): its versions, the steps with who approves them and
 * by when, "Approve" for the steps the person may approve now, "Request corrections", "Add version", the workflow
 * editor and the history. Shown in the work item detail and in the peek view; nothing for other work items.
 */
export const AcceptancePanel = observer(function AcceptancePanel(props: TProps) {
  const { workspaceSlug, issueId } = props;
  const isApproval = useIsApprovalWorkItem(workspaceSlug, issueId);
  if (!isApproval) return null;
  return <AcceptancePanelContent {...props} />;
});

const AcceptancePanelContent = observer(function AcceptancePanelContent(props: TProps) {
  const { workspaceSlug, projectId, issueId, disabled = false } = props;
  const { t } = useTranslation();
  const annotations = useDocumentAnnotation();
  const { allowPermissions } = useUserPermissions();
  const { approval, isLoading, error: loadError, refresh } = useAcceptance(workspaceSlug, projectId, issueId, true);
  // states
  const [openNumber, setOpenNumber] = useState<number | undefined>(undefined);
  const [isEditing, setIsEditing] = useState(false);
  const [isChoosing, setIsChoosing] = useState(false);
  const [isRequesting, setIsRequesting] = useState(false);
  const [delegatingStepId, setDelegatingStepId] = useState<string | undefined>(undefined);
  const [tab, setTab] = useState<string>("approval");

  const {
    latestNumber,
    revision,
    documentId,
    documentDetail,
    versions,
    shownNumber,
    isViewingOlder,
    olderDetail,
    setViewedNumber,
  } = useAcceptanceVersions(workspaceSlug, projectId, issueId, approval);
  const { busyStepId, approve, requestCorrections, addVersion, withdrawVersion, deleteVersion, saveWorkflow } =
    useAcceptanceActions({
      workspaceSlug,
      projectId,
      issueId,
      currentVersion: approval?.current_version,
      refresh,
      onApproved: () => setIsChoosing(false),
      onVersionAdded: () => setViewedNumber(undefined),
      onVersionWithdrawn: () => setViewedNumber(undefined),
      onFileRemoved: () => setViewedNumber(undefined),
    });
  const sourceOf = useVersionSource(workspaceSlug, projectId, documentDetail);

  if (!approval) {
    return (
      <section className="rounded-lg border border-subtle p-4" data-testid="acceptance-panel">
        <p className="text-body-xs-regular text-tertiary">
          {loadError
            ? getApprovalErrorMessage(loadError, t("approval.load_error"), t)
            : isLoading
              ? t("loading")
              : null}
        </p>
      </section>
    );
  }

  // derived values
  const canUpload = allowPermissions([EUserPermissions.ADMIN, EUserPermissions.MEMBER], EUserPermissionsLevel.PROJECT);
  const isPaused = approval.status === "corrections_requested";
  const approvedCount = getApprovedStepCount(approval);
  const myAvailable = getMyAvailableSteps(approval);
  const controls = getAcceptanceControls({
    approval,
    disabled,
    canUpload,
    availableStepCount: myAvailable.length,
  });
  const versionRows = buildVersionRows(versions ?? [], approvedCount);
  const stepRows = getPanelStepRows(approval, isViewingOlder, olderDetail);

  // the viewer: the version opened, and the others to compare it with
  const toRef = (row: TApprovalVersionRow) => ({
    workspaceSlug,
    projectId,
    documentId: row.documentId ?? "",
    number: row.documentVersionNumber ?? 0,
    isLatest: row.isLatest,
  });
  const compareWith = getCompareList(versionRows, openNumber, sourceOf, toRef);

  // the open remarks of the version count as the reason (decision 2): know them before asking
  const remarkTarget = getRemarkTarget(approval);
  const startRequestingCorrections = () => {
    if (remarkTarget) {
      void annotations.fetchAnnotations({ workspaceSlug, projectId, ...remarkTarget, isLatest: true });
    }
    setIsRequesting(true);
  };
  const countOpenRemarks = () => {
    if (!latestNumber || !remarkTarget) return 0;
    const list = annotations.getAnnotations(remarkTarget);
    return list ? openRemarkCount(list) : 0;
  };

  return (
    <section className="space-y-4 rounded-lg border border-subtle p-4" data-testid="acceptance-panel">
      <AcceptanceHeader
        status={approval.status}
        controls={controls}
        approvedCount={approvedCount}
        totalSteps={approval.steps.length}
        onConfigure={() => setIsEditing(true)}
      />

      <Tabs variant="underline" value={tab} onValueChange={(value) => setTab(String(value))}>
        <TabsList>
          <Tab value="approval" label={t("approval.tabs.approval")} />
          <Tab value="history" label={t("history")} />
        </TabsList>
        <TabsPanel value="approval">
          <div className="space-y-4 pt-3">
            <ApprovalBanner status={approval.status} />
            <AcceptanceActionBar
              workspaceSlug={workspaceSlug}
              projectId={projectId}
              issueId={issueId}
              documentId={documentId}
              controls={controls}
              onUploaded={addVersion}
              onChooseApproval={() => setIsChoosing(true)}
              onRequestCorrections={startRequestingCorrections}
            />
            <AcceptanceVersionsSection
              rows={versionRows}
              shownNumber={shownNumber}
              latestNumber={latestNumber}
              getSource={sourceOf}
              onSelect={setViewedNumber}
              onOpen={setOpenNumber}
              withdrawableNumber={approval.can_withdraw_version && !disabled ? latestNumber : undefined}
              onWithdraw={withdrawVersion}
              onDelete={disabled ? undefined : deleteVersion}
            />
            <CorrectionAnswersSection
              workspaceSlug={workspaceSlug}
              projectId={projectId}
              issueId={issueId}
              shownNumber={shownNumber}
              revision={revision}
              canAnswer={approval.can_configure && !disabled && !isViewingOlder}
            />
            <AcceptanceStepsSection
              rows={stepRows}
              shownNumber={shownNumber}
              isViewingOlder={isViewingOlder}
              isLoading={isViewingOlder && !olderDetail}
              isPaused={isPaused}
              approvableIds={approval.my_available_step_ids}
              delegableIds={disabled ? [] : (approval.delegable_step_ids ?? [])}
              busyStepId={busyStepId}
              onApprove={(stepId) => {
                if (!disabled) void approve(stepId);
              }}
              onDelegate={setDelegatingStepId}
            />
          </div>
        </TabsPanel>
        <TabsPanel value="history">
          <div className="pt-3">
            <AcceptanceHistory
              workspaceSlug={workspaceSlug}
              projectId={projectId}
              issueId={issueId}
              revision={revision}
            />
          </div>
        </TabsPanel>
      </Tabs>

      <AcceptanceDialogs
        workspaceSlug={workspaceSlug}
        projectId={projectId}
        issueId={issueId}
        approval={approval}
        initialDraft={draftFromSteps(approval.steps)}
        myAvailable={myAvailable}
        busyStepId={busyStepId}
        isEditing={isEditing}
        isChoosing={isChoosing}
        isRequesting={isRequesting}
        delegatingStep={approval.steps.find((step) => step.id === delegatingStepId)}
        openRemarks={countOpenRemarks}
        onCloseEditor={() => setIsEditing(false)}
        onCloseChoosing={() => setIsChoosing(false)}
        onCloseRequesting={() => setIsRequesting(false)}
        onCloseDelegating={() => setDelegatingStepId(undefined)}
        onSaveWorkflow={saveWorkflow}
        onApprove={(stepId) => void approve(stepId)}
        onSubmitCorrections={requestCorrections}
      />
      <AcceptanceViewer
        openRow={versionRows.find((row) => row.number === openNumber)}
        getSource={sourceOf}
        toRef={toRef}
        compareWith={compareWith}
        onClose={() => setOpenNumber(undefined)}
      />
    </section>
  );
});
