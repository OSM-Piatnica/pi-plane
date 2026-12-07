/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { useTranslation } from "@plane/i18n";
import { getLiteWorkItemPath } from "@/helpers/lite-detail";
import type { TLiteReviewDecision } from "@/helpers/lite-detail";
import { useIssueDetail } from "@/hooks/store/use-issue-detail";
import { useMember } from "@/hooks/store/use-member";
import { useProject } from "@/hooks/store/use-project";
import { useLocalizedDates } from "@/hooks/use-localized-dates";
import { LiteDetailLink } from "./link";

type Props = {
  workspaceSlug: string;
  step: TLiteReviewDecision["step"];
  /** The acceptance's work item, the parent of the review */
  acceptanceIssueId: string;
};

/** The step of a review: its title and status, its name and approver, the acceptance it belongs to, and who decided */
export const LiteReviewSummary = observer(function LiteReviewSummary(props: Props) {
  const { workspaceSlug, step, acceptanceIssueId } = props;
  const { t } = useTranslation();
  const { formatDate } = useLocalizedDates();
  const { getUserDetails } = useMember();
  const { getProjectIdentifierById } = useProject();
  const {
    issue: { getIssueById },
  } = useIssueDetail();

  const acceptance = getIssueById(acceptanceIssueId);
  const approver = getUserDetails(step.approver_id ?? "")?.display_name;
  const decidedBy = getUserDetails(step.decision?.decided_by ?? "")?.display_name;
  const acceptanceKey = acceptance ? getProjectIdentifierById(acceptance.project_id) : "";

  return (
    <>
      <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <h2 id="lite-detail-review" className="text-h5-medium text-primary">
          {t("lite.detail.review.title")}
        </h2>
        <span className="rounded-sm bg-layer-2 px-1.5 text-12 font-medium text-secondary">
          {t(`lite.detail.review.status.${step.status}`)}
        </span>
      </div>
      <p className="text-13 text-secondary">
        {step.name}
        {approver && (
          <span className="text-tertiary">{` · ${t("lite.detail.review.approver", { name: approver })}`}</span>
        )}
      </p>
      {acceptance && (
        <p className="text-12 text-tertiary">
          {t("lite.detail.review.acceptance")}{" "}
          <LiteDetailLink
            href={getLiteWorkItemPath(workspaceSlug, acceptanceKey, acceptance.sequence_id)}
            className="text-accent-primary hover:underline"
          >
            {`${acceptanceKey}-${acceptance.sequence_id} ${acceptance.name}`}
          </LiteDetailLink>
        </p>
      )}
      {step.status === "approved" && step.decision?.decided_at && (
        <p className="text-13 text-secondary">
          {t("lite.detail.review.decided", { name: decidedBy ?? "", date: formatDate(step.decision.decided_at) })}
        </p>
      )}
    </>
  );
});
