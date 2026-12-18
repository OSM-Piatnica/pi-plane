/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import { observer } from "mobx-react";
import { useParams, useRouter } from "next/navigation";
import { Button } from "@makeplane/propel/components/button";
import { Menu, MenuContent, MenuItem } from "@makeplane/propel/components/menu";
import { SplitButton } from "@makeplane/propel/components/split-button";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { CreateUpdateIssueModal } from "@/components/issues/issue-modal/modal";
import { ApprovalsHome } from "@/components/approvals/approvals-home";
import { ApprovalsPageHeader } from "@/components/approvals/page-header";
import { useApprovalsHome } from "@/components/approvals/use-approvals-home";
import { getApprovalDetailPath, getApprovalsPath } from "@/helpers/approvals";
import { useProject } from "@/hooks/store/use-project";
import { useUser } from "@/hooks/store/user/user-user";

/** The Approvals app: cards, board and list of the acceptances the person approves or owns (`docs/approvals-app.md`) */
function ApprovalsPage() {
  const { t } = useTranslation();
  const { workspaceSlug } = useParams();
  const router = useRouter();
  const slug = workspaceSlug?.toString() ?? "";
  const [isCreateOpen, setIsCreateOpen] = useState(false);
  const { getProjectById } = useProject();
  const { projectsWithCreatePermissions } = useUser();
  // An acceptance is a work item of the approval type, so only projects that use work item types can have one
  const acceptanceProjectIds = Object.keys(projectsWithCreatePermissions ?? {}).filter(
    (projectId) => getProjectById(projectId)?.is_issue_type_enabled
  );
  const handleNewAcceptance = () => {
    if (acceptanceProjectIds.length > 0) {
      setIsCreateOpen(true);
      return;
    }
    setToast({ type: "info", title: t("approvals_app.new"), message: t("approvals_app.new_unavailable") });
  };
  const { section, isRefreshing, refresh, exportApprovals, isExporting } = useApprovalsHome(slug);

  return (
    <>
      <ApprovalsPageHeader
        title={t(`approvals_app.sections.${section}`)}
        appHref={getApprovalsPath(slug)}
        isRefreshing={isRefreshing}
        onRefresh={refresh}
        actions={
          <>
            {/* Excel by default; the arrow offers the CSV file as well */}
            <Menu>
              <SplitButton
                variant="secondary"
                size="md"
                label={t("approvals_app.export.button")}
                menuLabel={t("approvals_app.export.more_formats")}
                loading={isExporting}
                onClick={() => void exportApprovals("xlsx")}
              />
              <MenuContent>
                <MenuItem label={t("approvals_app.export.xlsx")} onClick={() => void exportApprovals("xlsx")} />
                <MenuItem label={t("approvals_app.export.csv")} onClick={() => void exportApprovals("csv")} />
              </MenuContent>
            </Menu>
            <Button
              variant="primary"
              size="md"
              stretch="auto"
              label={t("approvals_app.new")}
              onClick={handleNewAcceptance}
            />
          </>
        }
      />
      {/* A new work item of the project's approval type: the server gives it its acceptance */}
      <CreateUpdateIssueModal
        isOpen={isCreateOpen}
        onClose={() => setIsCreateOpen(false)}
        startAsAcceptance
        allowedProjectIds={acceptanceProjectIds}
        withDraftIssueWrapper={false}
        modalTitle={t("approvals_app.new")}
        onSubmit={async (issue) => {
          if (issue.project_id && issue.id) router.push(getApprovalDetailPath(slug, issue.project_id, issue.id));
        }}
      />
      <ApprovalsHome workspaceSlug={slug} />
    </>
  );
}

export default observer(ApprovalsPage);
