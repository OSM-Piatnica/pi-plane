/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { Tab, Tabs, TabsList, TabsPanel } from "@makeplane/propel/components/tabs";
import { useState } from "react";
import { useTranslation } from "@plane/i18n";
import type { TApproval } from "@plane/types";
import { getApprovedStepCount } from "@plane/utils";
import { AcceptanceHistory } from "@/components/acceptance/acceptance-history";
import {
  AcceptanceActionBar,
  AcceptanceHeader,
  AcceptanceStepsSection,
  AcceptanceVersionsSection,
  ApprovalBanner,
} from "@/components/acceptance/acceptance-panel-parts";
import { CorrectionAnswersSection } from "@/components/acceptance/correction-answers-section";
import { DocumentVersionPane } from "@/components/document-annotations";
import type { useApprovalScreen } from "./use-approval-screen";

type TScreen = ReturnType<typeof useApprovalScreen>;
type TIds = { workspaceSlug: string; projectId: string; issueId: string };

/** The left column: the versions, newest first, with thumbnails; the one picked is shown in the middle. */
export function VersionsColumn(props: { screen: TScreen }) {
  const { approval, versionRows, versions, sourceOf, actions } = props.screen;
  return (
    <aside className="min-h-0 overflow-y-auto border-b border-subtle p-3 lg:border-r lg:border-b-0">
      <AcceptanceVersionsSection
        rows={versionRows}
        shownNumber={versions.shownNumber}
        latestNumber={versions.latestNumber}
        getSource={sourceOf}
        onSelect={versions.setViewedNumber}
        onOpen={versions.setViewedNumber}
        withdrawableNumber={approval?.can_withdraw_version ? versions.latestNumber : undefined}
        onWithdraw={actions.withdrawVersion}
        onDelete={actions.deleteVersion}
      />
    </aside>
  );
}

/** The middle: the file of the version picked, with the remarks and their tools (C3). */
export function ViewerColumn(props: { screen: TScreen; workspaceSlug: string; projectId: string }) {
  const { screen, workspaceSlug, projectId } = props;
  const { t } = useTranslation();
  const { shownRow, sourceOf } = screen;
  const source = shownRow ? sourceOf(shownRow) : undefined;
  return (
    <section className="flex min-h-96 min-w-0 flex-col" aria-label={t("approvals_app.detail.viewer")}>
      {shownRow && source ? (
        <DocumentVersionPane
          current={{
            source,
            version: {
              workspaceSlug,
              projectId,
              documentId: shownRow.documentId ?? "",
              number: shownRow.documentVersionNumber ?? 0,
              isLatest: shownRow.isLatest,
            },
          }}
        />
      ) : (
        <p className="p-6 text-13 text-tertiary">{shownRow ? t("loading") : t("approvals_app.detail.no_version")}</p>
      )}
    </section>
  );
}

type TSideProps = TIds & { screen: TScreen; approval: TApproval };

/** The right column: the status, the actions, the steps of the version shown, and the history. */
export function StepsColumn(props: TSideProps) {
  const { screen, approval, workspaceSlug, projectId, issueId } = props;
  const { t } = useTranslation();
  const [tab, setTab] = useState("approval");
  const { controls, versions, actions, dialogs } = screen;
  if (!controls) return null;
  return (
    <aside className="min-h-0 space-y-3 overflow-y-auto border-t border-subtle p-3 lg:border-t-0 lg:border-l">
      <AcceptanceHeader
        status={approval.status}
        controls={controls}
        approvedCount={getApprovedStepCount(approval)}
        totalSteps={approval.steps.length}
        onConfigure={() => dialogs.setIsEditing(true)}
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
              documentId={versions.documentId}
              controls={controls}
              onUploaded={actions.addVersion}
              onChooseApproval={() => dialogs.setIsChoosing(true)}
              onRequestCorrections={screen.startRequestingCorrections}
            />
            <CorrectionAnswersSection
              workspaceSlug={workspaceSlug}
              projectId={projectId}
              issueId={issueId}
              shownNumber={versions.shownNumber}
              revision={versions.revision}
              canAnswer={approval.can_configure && !versions.isViewingOlder}
            />
            <AcceptanceStepsSection
              rows={screen.stepRows}
              shownNumber={versions.shownNumber}
              isViewingOlder={versions.isViewingOlder}
              isLoading={versions.isViewingOlder && !versions.olderDetail}
              isPaused={approval.status === "corrections_requested"}
              approvableIds={approval.my_available_step_ids}
              delegableIds={approval.delegable_step_ids ?? []}
              busyStepId={actions.busyStepId}
              onApprove={(stepId) => void actions.approve(stepId)}
              onDelegate={dialogs.setDelegatingStepId}
            />
          </div>
        </TabsPanel>
        <TabsPanel value="history">
          <div className="pt-3">
            <AcceptanceHistory
              workspaceSlug={workspaceSlug}
              projectId={projectId}
              issueId={issueId}
              revision={versions.revision}
            />
          </div>
        </TabsPanel>
      </Tabs>
    </aside>
  );
}
