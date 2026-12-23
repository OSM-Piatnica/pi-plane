/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { Badge } from "@makeplane/propel/components/badge";
import type { BadgeVariant } from "@makeplane/propel/components/badge";
import { Button } from "@makeplane/propel/components/button";
// plane imports
import { useTranslation } from "@plane/i18n";
import type { TApproval, TApprovalStatus, TDocumentUploadResult, TDocumentVersionRef } from "@plane/types";
import { getBannerTone } from "@plane/utils";
import type { TAcceptanceControls, TApprovalStepRow, TApprovalVersionRow } from "@plane/utils";
// components
import { DocumentUploadButton } from "@/components/document-upload/document-upload-button";
import { DocumentVersionViewer } from "@/components/document-annotations";
import type { TAnnotatedVersion } from "@/components/document-annotations";
import type { TDocumentSource } from "@/components/document-viewer";
// local imports
import { AcceptanceSteps } from "./acceptance-steps";
import { Tip } from "./tip";
import { AcceptanceVersionList } from "./version-list";

const STATUS_BADGE: Record<TApprovalStatus, BadgeVariant> = {
  preparation: "neutral",
  in_approval: "info",
  corrections_requested: "danger",
  approved: "success",
};

const BANNER_TONE_CLASS = {
  danger: "bg-danger-subtle",
  success: "bg-success-subtle",
  neutral: "bg-layer-1",
};

type THeaderProps = {
  status: TApprovalStatus;
  controls: TAcceptanceControls;
  approvedCount: number;
  totalSteps: number;
  onConfigure: () => void;
};

/** The title with the status, the progress, and "Configure workflow". */
export const AcceptanceHeader = (props: THeaderProps) => {
  const { status, controls, approvedCount, totalSteps, onConfigure } = props;
  const { t } = useTranslation();
  return (
    <div className="flex flex-wrap items-center justify-between gap-2">
      <div className="flex items-center gap-2">
        <h3 className="text-body-md-medium text-primary">{t("approval.title")}</h3>
        <Badge variant={STATUS_BADGE[status]} size="sm" label={t(`approval.status.${status}`)} />
        {controls.showProgress && (
          <span className="text-body-xs-regular text-tertiary" data-testid="acceptance-progress">
            {t("approval.approved_count", { approved: approvedCount, total: totalSteps })}
          </span>
        )}
      </div>
      {controls.showConfigure && (
        <Tip label={t("approval.tooltips.configure_workflow")}>
          <Button
            variant="secondary"
            size="sm"
            stretch="auto"
            label={t("approval.configure_workflow")}
            onClick={onConfigure}
          />
        </Tip>
      )}
    </div>
  );
};

export const ApprovalBanner = (props: { status: TApproval["status"] }) => {
  const { t } = useTranslation();
  const { status } = props;
  const tone = getBannerTone(status);
  if (!tone) return null;
  return (
    <p
      className={`rounded-md p-3 text-body-xs-regular text-secondary ${BANNER_TONE_CLASS[tone]}`}
      data-testid="acceptance-banner"
    >
      {t(`approval.banner.${status}`)}
    </p>
  );
};

type TActionBarProps = {
  workspaceSlug: string;
  projectId: string;
  issueId: string;
  documentId: string | undefined;
  controls: TAcceptanceControls;
  onUploaded: (result: TDocumentUploadResult) => Promise<void>;
  onChooseApproval: () => void;
  onRequestCorrections: () => void;
};

/** "Add version", "Choose approval" and "Request corrections": the ones the person may use. */
export const AcceptanceActionBar = (props: TActionBarProps) => {
  const {
    workspaceSlug,
    projectId,
    issueId,
    documentId,
    controls,
    onUploaded,
    onChooseApproval,
    onRequestCorrections,
  } = props;
  const { t } = useTranslation();
  return (
    <div className="flex flex-wrap items-center gap-2">
      {controls.showUpload && (
        <DocumentUploadButton
          workspaceSlug={workspaceSlug}
          projectId={projectId}
          target={documentId ? { documentId } : { issueId }}
          label={t("approval.add_version")}
          variant={controls.uploadIsPrimary ? "primary" : "secondary"}
          onUploaded={onUploaded}
        />
      )}
      {controls.showApprove && (
        <Tip label={t("approval.tooltips.choose_approval")}>
          <Button
            variant="secondary"
            size="md"
            stretch="auto"
            label={t("approval.choose_approval")}
            onClick={onChooseApproval}
          />
        </Tip>
      )}
      {controls.showRequestCorrections && (
        <Tip label={t("approval.tooltips.request_corrections")}>
          <Button
            variant="danger-outline"
            size="md"
            stretch="auto"
            label={t("approval.request_corrections")}
            onClick={onRequestCorrections}
          />
        </Tip>
      )}
    </div>
  );
};

type TVersionsSectionProps = {
  rows: TApprovalVersionRow[];
  shownNumber: number | undefined;
  latestNumber: number | undefined;
  getSource: (row: TApprovalVersionRow) => TDocumentSource | undefined;
  onSelect: (number: number | undefined) => void;
  onOpen: (number: number) => void;
  withdrawableNumber?: number;
  onWithdraw?: (number: number) => Promise<void>;
  /** Removes the file of a version for good (C8d); the rows say who may. */
  onDelete?: (number: number, reason: string) => Promise<void>;
};

export const AcceptanceVersionsSection = (props: TVersionsSectionProps) => {
  const { rows, shownNumber, latestNumber, getSource, onSelect, onOpen, withdrawableNumber, onWithdraw, onDelete } =
    props;
  const { t } = useTranslation();
  if (rows.length === 0) return null;
  return (
    <div className="space-y-2">
      <h4 className="text-body-sm-medium text-secondary">{t("approval.versions")}</h4>
      <AcceptanceVersionList
        rows={rows}
        selectedNumber={shownNumber ?? 0}
        getSource={getSource}
        onSelect={(number) => onSelect(number === latestNumber ? undefined : number)}
        onOpen={onOpen}
        withdrawableNumber={withdrawableNumber}
        onWithdraw={onWithdraw}
        onDelete={onDelete}
      />
    </div>
  );
};

type TStepsSectionProps = {
  rows: TApprovalStepRow[];
  shownNumber: number | undefined;
  isViewingOlder: boolean;
  isLoading: boolean;
  isPaused: boolean;
  approvableIds: string[];
  /** The steps the person may hand to someone else (C8a). */
  delegableIds: string[];
  busyStepId: string | undefined;
  onApprove: (stepId: string) => void;
  onDelegate: (stepId: string) => void;
};

/** The steps of the version shown, with a note when it is an older one. */
export const AcceptanceStepsSection = (props: TStepsSectionProps) => {
  const { rows, shownNumber, isViewingOlder, isLoading, isPaused, approvableIds, delegableIds, busyStepId } = props;
  const { onApprove, onDelegate } = props;
  const { t } = useTranslation();
  return (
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
      {isLoading ? (
        <p className="text-body-xs-regular text-tertiary">{t("loading")}</p>
      ) : (
        <AcceptanceSteps
          rows={rows}
          isCurrent={!isViewingOlder}
          isPaused={isPaused}
          approvableIds={approvableIds}
          delegableIds={delegableIds}
          busyStepId={busyStepId}
          onApprove={onApprove}
          onDelegate={onDelegate}
        />
      )}
      <p className="text-12 text-tertiary">{t("approval.all_steps_required")}</p>
    </div>
  );
};

type TViewerProps = {
  openRow: TApprovalVersionRow | undefined;
  getSource: (row: TApprovalVersionRow) => TDocumentSource | undefined;
  toRef: (row: TApprovalVersionRow) => TDocumentVersionRef;
  compareWith: TAnnotatedVersion[];
  onClose: () => void;
};

/** The viewer of the version opened, with the others to compare it with; nothing while none is opened. */
export const AcceptanceViewer = (props: TViewerProps) => {
  const { openRow, getSource, toRef, compareWith, onClose } = props;
  const openSource = openRow ? getSource(openRow) : undefined;
  if (!openRow || !openSource) return null;
  return (
    <DocumentVersionViewer
      isOpen
      onClose={onClose}
      current={{ source: openSource, version: toRef(openRow) }}
      compareWith={compareWith}
    />
  );
};
