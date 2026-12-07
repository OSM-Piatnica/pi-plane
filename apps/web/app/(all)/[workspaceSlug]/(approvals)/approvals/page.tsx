/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { useParams } from "next/navigation";
import { Button } from "@makeplane/propel/components/button";
import { useTranslation } from "@plane/i18n";
import { ApprovalsHome } from "@/components/approvals/approvals-home";
import { ApprovalsPageHeader } from "@/components/approvals/page-header";
import { useApprovalsHome } from "@/components/approvals/use-approvals-home";
import { getApprovalsPath } from "@/helpers/approvals";

/** The Approvals app: cards, board and list of the acceptances the person approves or owns (`docs/approvals-app.md`) */
function ApprovalsPage() {
  const { t } = useTranslation();
  const { workspaceSlug } = useParams();
  const slug = workspaceSlug?.toString() ?? "";
  const { section, isRefreshing, refresh, exportCsv, isExporting } = useApprovalsHome(slug);

  return (
    <>
      <ApprovalsPageHeader
        title={t(`approvals_app.sections.${section}`)}
        appHref={getApprovalsPath(slug)}
        isRefreshing={isRefreshing}
        onRefresh={refresh}
        actions={
          <Button
            variant="secondary"
            size="md"
            stretch="auto"
            label={t("approvals_app.export.button")}
            loading={isExporting}
            onClick={() => void exportCsv()}
          />
        }
      />
      <ApprovalsHome workspaceSlug={slug} />
    </>
  );
}

export default observer(ApprovalsPage);
