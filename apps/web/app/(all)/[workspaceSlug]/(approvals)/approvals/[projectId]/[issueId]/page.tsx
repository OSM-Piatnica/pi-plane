/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { useParams } from "next/navigation";
import { ApprovalScreen } from "@/components/approvals/detail/approval-screen";
import { getApprovalsPath } from "@/helpers/approvals";

/** The Layout / Artwork page of one acceptance at `/:workspaceSlug/approvals/:projectId/:issueId/` */
function ApprovalDetailPage() {
  const { workspaceSlug, projectId, issueId } = useParams();
  const slug = workspaceSlug?.toString() ?? "";
  if (!projectId || !issueId) return null;
  return (
    <ApprovalScreen
      workspaceSlug={slug}
      projectId={projectId.toString()}
      issueId={issueId.toString()}
      appHref={getApprovalsPath(slug)}
    />
  );
}

export default observer(ApprovalDetailPage);
