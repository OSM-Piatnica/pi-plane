/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import { observer } from "mobx-react";
import useSWR from "swr";
// plane imports
import { Badge } from "@makeplane/propel/components/badge";
import type { BadgeVariant } from "@makeplane/propel/components/badge";
import { Button } from "@makeplane/propel/components/button";
import { Tab, Tabs, TabsList, TabsPanel } from "@makeplane/propel/components/tabs";
import { setToast } from "@plane/blocks/toast";
import { EUserPermissions, EUserPermissionsLevel } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import type { TApproval, TApprovalStatus, TDocumentDetail, TDocumentUploadResult } from "@plane/types";
import {
  buildVersionRows,
  draftFromSteps,
  draftToPayload,
  getApprovedStepCount,
  getMyAvailableSteps,
  rowsOfCurrentSteps,
  rowsOfVersion,
} from "@plane/utils";
import type { TApprovalVersionRow, TWorkflowDraftStep } from "@plane/utils";
// components
import { DocumentUploadButton } from "@/components/document-upload/document-upload-button";
import { DocumentVersionViewer, openRemarkCount } from "@/components/document-annotations";
import type { TDocumentSource } from "@/components/document-viewer";
// helpers
import { getApprovalErrorMessage } from "@/helpers/approval-error";
import { getDocumentVersionSource } from "@/helpers/document-source";
// hooks
import { useApproval } from "@/hooks/store/use-approval";
import { useDocumentAnnotation } from "@/hooks/store/use-document-annotation";
import { useIssueDetail } from "@/hooks/store/use-issue-detail";
import { useUser, useUserPermissions } from "@/hooks/store/user";
// services
import { DocumentService } from "@/services/document/document.service";
// local imports
import { AcceptanceHistory } from "./acceptance-history";
import { AcceptanceSteps } from "./acceptance-steps";
import { ChooseApprovalDialog } from "./choose-approval-dialog";
import { CorrectionsDialog } from "./corrections-dialog";
import { useAcceptance, useIsApprovalWorkItem } from "./use-acceptance";
import { AcceptanceVersionList } from "./version-list";
import { WorkflowEditorDialog } from "./workflow-editor-dialog";

const documentService = new DocumentService();

const STATUS_BADGE: Record<TApprovalStatus, BadgeVariant> = {
  preparation: "neutral",
  in_approval: "info",
  corrections_requested: "danger",
  approved: "success",
};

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
  const store = useApproval();
  const annotations = useDocumentAnnotation();
  const { data: currentUser } = useUser();
  const { allowPermissions } = useUserPermissions();
  const { fetchIssue, fetchActivities } = useIssueDetail();
  const { approval, isLoading, error: loadError, refresh } = useAcceptance(workspaceSlug, projectId, issueId, true);
  // states
  const [viewedNumber, setViewedNumber] = useState<number | undefined>(undefined);
  const [openNumber, setOpenNumber] = useState<number | undefined>(undefined);
  const [isEditing, setIsEditing] = useState(false);
  const [isChoosing, setIsChoosing] = useState(false);
  const [isRequesting, setIsRequesting] = useState(false);
  const [busyStepId, setBusyStepId] = useState<string | undefined>(undefined);
  const [tab, setTab] = useState<string>("approval");

  const latestNumber = approval?.current_version ?? undefined;
  const revision = approval
    ? `${approval.status}:${approval.current_version}:${approval.latest_version?.decision_count ?? 0}`
    : "none";
  const documentId = approval?.document_id ?? undefined;

  // the file (name and type) of the acceptance's document; read again when a version is added
  const { data: documentDetail } = useSWR<TDocumentDetail>(
    documentId ? `ACCEPTANCE_DOCUMENT_${documentId}_${latestNumber}` : null,
    () => documentService.retrieve(workspaceSlug, projectId, documentId!),
    { revalidateOnFocus: false }
  );
  useSWR(
    approval ? `ACCEPTANCE_VERSIONS_${issueId}_${revision}` : null,
    () => store.fetchVersions(workspaceSlug, projectId, issueId),
    { revalidateOnFocus: false }
  );
  const versions = store.getVersions(issueId);

  // an older version, with its own workflow and decisions
  const shownNumber = viewedNumber ?? latestNumber;
  const isViewingOlder = shownNumber !== undefined && latestNumber !== undefined && shownNumber < latestNumber;
  useSWR(
    isViewingOlder ? `ACCEPTANCE_VERSION_${issueId}_${shownNumber}_${revision}` : null,
    () => store.fetchVersionDetail(workspaceSlug, projectId, issueId, shownNumber!),
    { revalidateOnFocus: false }
  );
  const olderDetail = isViewingOlder ? store.getVersionDetail(issueId, shownNumber!) : undefined;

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
  const canApprove = !disabled && myAvailable.length > 0 && !isPaused;
  const versionRows = buildVersionRows(versions ?? [], approvedCount);
  const stepRows = isViewingOlder
    ? olderDetail
      ? rowsOfVersion(olderDetail)
      : []
    : rowsOfCurrentSteps(approval.steps);
  const stepRowsLoading = isViewingOlder && !olderDetail;

  const sourceOf = (row: TApprovalVersionRow): TDocumentSource | undefined => {
    if (!documentDetail || row.documentVersionNumber === null || !row.documentId) return undefined;
    return getDocumentVersionSource({
      version: {
        workspaceSlug,
        projectId,
        documentId: row.documentId,
        number: row.documentVersionNumber,
      },
      name: documentDetail.name,
      mimeType: documentDetail.mime_type,
      caption: t("approval.version_number", { number: row.number }),
    });
  };

  const afterChange = async () => {
    // the work item moved with the acceptance: its state, and the steps' states, are the engine's
    await Promise.allSettled([
      fetchIssue(workspaceSlug, projectId, issueId),
      fetchActivities(workspaceSlug, projectId, issueId, "mutate"),
    ]);
  };

  const fail = (error: unknown, fallbackKey: string) =>
    setToast({
      type: "error",
      title: t("toast.error"),
      message: getApprovalErrorMessage(error, t(fallbackKey), t),
    });

  const approve = async (stepId: string) => {
    setBusyStepId(stepId);
    try {
      await store.approveStep(workspaceSlug, projectId, issueId, stepId);
      setToast({ type: "success", title: t("toast.success"), message: t("approval.toasts.approved") });
      setIsChoosing(false);
      void afterChange();
    } catch (error) {
      fail(error, "approval.toasts.approve_failed");
      // another person may have decided, or the conditions changed: show what is true now
      void refresh();
    } finally {
      setBusyStepId(undefined);
    }
  };

  const requestCorrections = async (comment: string) => {
    try {
      await store.requestCorrections(workspaceSlug, projectId, issueId, comment);
      setToast({ type: "success", title: t("toast.success"), message: t("approval.toasts.corrections_requested") });
      void afterChange();
    } catch (error) {
      fail(error, "approval.toasts.corrections_failed");
      throw error;
    }
  };

  const addVersion = async (result: TDocumentUploadResult) => {
    try {
      await store.addVersion(workspaceSlug, projectId, issueId, result.version.id);
      setViewedNumber(undefined);
      setToast({ type: "success", title: t("toast.success"), message: t("approval.toasts.version_added") });
      void afterChange();
    } catch (error) {
      fail(error, "approval.toasts.version_failed");
    }
  };

  const saveWorkflow = async (draft: TWorkflowDraftStep[]) => {
    const result = await store.replaceWorkflow(workspaceSlug, projectId, issueId, draftToPayload(draft));
    setToast({
      type: "success",
      title: t("toast.success"),
      message: result.reset
        ? t("approval.toasts.workflow_saved_reset", { number: approval.current_version ?? "" })
        : t("approval.toasts.workflow_saved"),
    });
    void afterChange();
  };

  // the viewer: the version opened, and the others to compare it with
  const openRow = versionRows.find((row) => row.number === openNumber);
  const openSource = openRow ? sourceOf(openRow) : undefined;
  const toRef = (row: TApprovalVersionRow) => ({
    workspaceSlug,
    projectId,
    documentId: row.documentId ?? "",
    number: row.documentVersionNumber ?? 0,
    isLatest: row.isLatest,
  });
  const compareWith = versionRows
    .filter((row) => row.number !== openNumber)
    .flatMap((row) => {
      const source = sourceOf(row);
      return source ? [{ source, version: toRef(row) }] : [];
    });

  const statusLabel = t(`approval.status.${approval.status}`);
  const initialDraft = draftFromSteps(approval.steps);
  const openRemarks = () => {
    if (
      !latestNumber ||
      !approval.latest_version?.document_id ||
      approval.latest_version.document_version_number === null
    )
      return 0;
    const list = annotations.getAnnotations({
      documentId: approval.latest_version.document_id,
      number: approval.latest_version.document_version_number,
    });
    return list ? openRemarkCount(list) : 0;
  };

  return (
    <section className="space-y-4 rounded-lg border border-subtle p-4" data-testid="acceptance-panel">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <h3 className="text-body-md-medium text-primary">{t("approval.title")}</h3>
          <Badge variant={STATUS_BADGE[approval.status]} size="sm" label={statusLabel} />
          {approval.status !== "preparation" && (
            <span className="text-body-xs-regular text-tertiary" data-testid="acceptance-progress">
              {t("approval.approved_count", { approved: approvedCount, total: approval.steps.length })}
            </span>
          )}
        </div>
        {approval.can_configure && !disabled && (
          <Button
            variant="secondary"
            size="sm"
            stretch="auto"
            label={t("approval.configure_workflow")}
            onClick={() => setIsEditing(true)}
          />
        )}
      </div>

      <Tabs variant="underline" value={tab} onValueChange={(value) => setTab(String(value))}>
        <TabsList>
          <Tab value="approval" label={t("approval.tabs.approval")} />
          <Tab value="history" label={t("history")} />
        </TabsList>
        <TabsPanel value="approval">
          <div className="space-y-4 pt-3">
            <ApprovalBanner status={approval.status} />

            <div className="flex flex-wrap items-center gap-2">
              {approval.can_configure && !disabled && canUpload && (
                <DocumentUploadButton
                  workspaceSlug={workspaceSlug}
                  projectId={projectId}
                  target={documentId ? { documentId } : { issueId }}
                  label={t("approval.add_version")}
                  variant={approval.status === "preparation" || isPaused ? "primary" : "secondary"}
                  onUploaded={addVersion}
                />
              )}
              {canApprove && (
                <Button
                  variant="secondary"
                  size="md"
                  stretch="auto"
                  label={t("approval.choose_approval")}
                  onClick={() => setIsChoosing(true)}
                />
              )}
              {approval.can_request_corrections && !disabled && (
                <Button
                  variant="danger-outline"
                  size="md"
                  stretch="auto"
                  label={t("approval.request_corrections")}
                  onClick={() => {
                    // the open remarks of the version count as the reason (decision 2): know them before asking
                    const version = approval.latest_version;
                    if (version?.document_id && version.document_version_number !== null) {
                      void annotations.fetchAnnotations({
                        workspaceSlug,
                        projectId,
                        documentId: version.document_id,
                        number: version.document_version_number,
                        isLatest: true,
                      });
                    }
                    setIsRequesting(true);
                  }}
                />
              )}
            </div>

            {versionRows.length > 0 && (
              <div className="space-y-2">
                <h4 className="text-body-sm-medium text-secondary">{t("approval.versions")}</h4>
                <AcceptanceVersionList
                  rows={versionRows}
                  selectedNumber={shownNumber ?? 0}
                  getSource={sourceOf}
                  onSelect={(number) => setViewedNumber(number === latestNumber ? undefined : number)}
                  onOpen={setOpenNumber}
                />
              </div>
            )}

            <div className="space-y-2">
              <h4 className="text-body-sm-medium text-secondary">
                {shownNumber ? t("approval.steps_of_version", { number: shownNumber }) : t("approval.steps")}
              </h4>
              {isViewingOlder && (
                <p
                  className="rounded-md bg-layer-1 p-2 text-body-xs-regular text-secondary"
                  data-testid="acceptance-older-note"
                >
                  {t("approval.older_version_note")}
                </p>
              )}
              {stepRowsLoading ? (
                <p className="text-body-xs-regular text-tertiary">{t("loading")}</p>
              ) : (
                <AcceptanceSteps
                  rows={stepRows}
                  isCurrent={!isViewingOlder}
                  isPaused={isPaused}
                  approvableIds={approval.my_available_step_ids}
                  busyStepId={busyStepId}
                  onApprove={(stepId) => {
                    if (!disabled) void approve(stepId);
                  }}
                />
              )}
              <p className="text-12 text-tertiary">{t("approval.all_steps_required")}</p>
            </div>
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

      {isEditing && (
        <WorkflowEditorDialog
          workspaceSlug={workspaceSlug}
          projectId={projectId}
          initial={initialDraft}
          latest={
            approval.latest_version && approval.current_version
              ? { number: approval.current_version, decisionCount: approval.latest_version.decision_count }
              : null
          }
          defaultApproverId={currentUser?.id ?? ""}
          defaultDueDate=""
          onClose={() => setIsEditing(false)}
          onSave={saveWorkflow}
          getErrorMessage={(error) => getApprovalErrorMessage(error, t("approval.toasts.workflow_failed"), t)}
        />
      )}
      {isChoosing && (
        <ChooseApprovalDialog
          steps={myAvailable}
          busyStepId={busyStepId}
          onClose={() => setIsChoosing(false)}
          onApprove={(stepId) => void approve(stepId)}
        />
      )}
      {isRequesting && latestNumber && (
        <CorrectionsDialog
          version={latestNumber}
          openRemarks={openRemarks()}
          onClose={() => setIsRequesting(false)}
          onSubmit={requestCorrections}
        />
      )}
      {openRow && openSource && (
        <DocumentVersionViewer
          isOpen
          onClose={() => setOpenNumber(undefined)}
          current={{ source: openSource, version: toRef(openRow) }}
          compareWith={compareWith}
        />
      )}
    </section>
  );
});

const ApprovalBanner = (props: { status: TApproval["status"] }) => {
  const { t } = useTranslation();
  const { status } = props;
  if (status === "in_approval") return null;
  const tone =
    status === "corrections_requested"
      ? "bg-danger-subtle"
      : status === "approved"
        ? "bg-success-subtle"
        : "bg-layer-1";
  return (
    <p className={`rounded-md p-3 text-body-xs-regular text-secondary ${tone}`} data-testid="acceptance-banner">
      {t(`approval.banner.${status}`)}
    </p>
  );
};
