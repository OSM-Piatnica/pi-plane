/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
// plane imports
import { useTranslation } from "@plane/i18n";
import { cn, getApprovalBarLabel } from "@plane/utils";
// local imports
import { useAcceptance, useIsApprovalWorkItem } from "./use-acceptance";

type TProps = {
  workspaceSlug: string | undefined;
  projectId: string | undefined;
  issueId: string;
};

/**
 * The label on the timeline bar of an acceptance: "v2 · 3/5 approved", or "corrections requested". Nothing for other
 * work items, and nothing before the first version. The acceptance is read through the approval store, one request per
 * acceptance on the chart (the timeline draws only the bars that are in view).
 */
export const AcceptanceBarLabel = observer(function AcceptanceBarLabel(props: TProps) {
  const { workspaceSlug, projectId, issueId } = props;
  const isApproval = useIsApprovalWorkItem(workspaceSlug, issueId);
  if (!isApproval) return null;
  return <AcceptanceBarLabelContent workspaceSlug={workspaceSlug} projectId={projectId} issueId={issueId} />;
});

const AcceptanceBarLabelContent = observer(function AcceptanceBarLabelContent(props: TProps) {
  const { workspaceSlug, projectId, issueId } = props;
  const { t } = useTranslation();
  const { approval } = useAcceptance(workspaceSlug, projectId, issueId, true, {
    // a bar is not a place to refetch on every focus: the panel and the store keep the acceptance current
    revalidateOnFocus: false,
  });
  const label = getApprovalBarLabel(approval);
  if (!label) return null;
  const text =
    label.kind === "corrections"
      ? t("approval.bar.corrections_requested")
      : t("approval.bar.progress", { version: label.version, approved: label.approved, total: label.total });
  return (
    <span
      className={cn(
        "mx-2 flex-shrink-0 rounded-sm px-1 text-11 font-medium",
        label.kind === "corrections" ? "bg-danger-subtle text-danger-primary" : "bg-layer-1 text-secondary"
      )}
      data-testid="acceptance-bar-label"
    >
      {text}
    </span>
  );
});
