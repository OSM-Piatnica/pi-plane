/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import { observer } from "mobx-react";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { getLiteErrorMessage } from "@/helpers/lite";
import {
  getLiteReviewDecision,
  getLiteWorkItemPath,
  LITE_CORRECTION_COMMENT_MAX,
  validateLiteCorrectionComment,
} from "@/helpers/lite-detail";
import { useIssueDetail } from "@/hooks/store/use-issue-detail";
import { useLite } from "@/hooks/store/use-lite";
import { useMember } from "@/hooks/store/use-member";
import { useProject } from "@/hooks/store/use-project";
import { useUser } from "@/hooks/store/user";
import { useLocalizedDates } from "@/hooks/use-localized-dates";
import { LiteDetailLink } from "./link";

type Props = {
  workspaceSlug: string;
  projectId: string;
  /** The review work item */
  issueId: string;
  /** The acceptance's work item, the parent of the review */
  acceptanceIssueId: string;
};

/**
 * The decision of a review work item, one step of an acceptance (`docs/acceptance.md`): the step, its status, and
 * for its approver "Approve" and "Request corrections" (with a required comment). The calls are the approval
 * endpoints of the acceptance; the full acceptance panel (versions, workflow, history) is in the Projects app.
 */
export const LiteReviewDecision = observer(function LiteReviewDecision(props: Props) {
  const { workspaceSlug, projectId, issueId, acceptanceIssueId } = props;
  const { t } = useTranslation();
  const { formatDate } = useLocalizedDates();
  const { data: currentUser } = useUser();
  const { getUserDetails } = useMember();
  const { getProjectIdentifierById } = useProject();
  const {
    issue: { getIssueById },
    fetchIssue,
  } = useIssueDetail();
  const { getApproval, fetchApproval, approveStep, requestCorrections } = useLite();
  const [isAsking, setIsAsking] = useState(false);
  const [comment, setComment] = useState("");
  const [isBusy, setIsBusy] = useState(false);

  const { error } = useSWR(["lite-approval", workspaceSlug, projectId, acceptanceIssueId], () =>
    fetchApproval(workspaceSlug, projectId, acceptanceIssueId)
  );
  const approval = getApproval(acceptanceIssueId);
  const decision = getLiteReviewDecision(approval, issueId, currentUser?.id);
  const acceptance = getIssueById(acceptanceIssueId);

  if (!decision) {
    return error ? (
      <p className="text-13 text-danger-primary">{getLiteErrorMessage(error, t("lite.detail.review.load_error"))}</p>
    ) : null;
  }

  const { step } = decision;
  const approver = getUserDetails(step.approver_id ?? "")?.display_name;
  const decidedBy = getUserDetails(step.decision?.decided_by ?? "")?.display_name;
  const commentProblem = validateLiteCorrectionComment(comment);

  const decide = async (action: () => Promise<void>, successKey: string) => {
    setIsBusy(true);
    try {
      await action();
      setToast({ type: "success", title: t("common.success"), message: t(successKey) });
      setIsAsking(false);
      setComment("");
      // the engine moves the review work item, so it is loaded again
      await fetchIssue(workspaceSlug, projectId, issueId).catch(() => undefined);
    } catch (decisionError) {
      setToast({
        type: "error",
        title: t("common.error.label"),
        message: getLiteErrorMessage(decisionError, t("lite.detail.review.error")),
      });
      // a refused decision usually means the acceptance moved on: show where it stands now
      await fetchApproval(workspaceSlug, projectId, acceptanceIssueId).catch(() => undefined);
    } finally {
      setIsBusy(false);
    }
  };

  return (
    <section aria-labelledby="lite-detail-review" className="space-y-3 rounded-md border border-subtle bg-layer-1 p-3">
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
            href={getLiteWorkItemPath(
              workspaceSlug,
              getProjectIdentifierById(acceptance.project_id),
              acceptance.sequence_id
            )}
            className="text-accent-primary hover:underline"
          >
            {`${getProjectIdentifierById(acceptance.project_id)}-${acceptance.sequence_id} ${acceptance.name}`}
          </LiteDetailLink>
        </p>
      )}
      {step.status === "approved" && step.decision?.decided_at && (
        <p className="text-13 text-secondary">
          {t("lite.detail.review.decided", { name: decidedBy ?? "", date: formatDate(step.decision.decided_at) })}
        </p>
      )}

      {(decision.canApprove || decision.canRequestCorrections) && !isAsking && (
        <div className="flex flex-wrap gap-2">
          {decision.canApprove && (
            <Button
              variant="primary"
              stretch="auto"
              size="sm"
              disabled={isBusy}
              onClick={() =>
                void decide(
                  () => approveStep(workspaceSlug, projectId, acceptanceIssueId, step.id),
                  "lite.detail.review.approved_toast"
                )
              }
              label={t("approve")}
            />
          )}
          {decision.canRequestCorrections && (
            <Button
              variant="secondary"
              stretch="auto"
              size="sm"
              disabled={isBusy}
              onClick={() => setIsAsking(true)}
              label={t("lite.detail.review.request_corrections")}
            />
          )}
        </div>
      )}

      {isAsking && (
        <form
          className="space-y-2"
          onSubmit={(event) => {
            event.preventDefault();
            if (commentProblem) return;
            void decide(
              () => requestCorrections(workspaceSlug, projectId, acceptanceIssueId, comment),
              "lite.detail.review.corrections_toast"
            );
          }}
        >
          <label htmlFor="lite-detail-corrections" className="text-12 text-secondary">
            {t("lite.detail.review.comment_label")}
          </label>
          <textarea
            id="lite-detail-corrections"
            value={comment}
            onChange={(event) => setComment(event.target.value)}
            rows={3}
            maxLength={LITE_CORRECTION_COMMENT_MAX}
            className="w-full rounded-md border border-subtle bg-surface-1 p-2 text-13 text-primary"
          />
          <div className="flex flex-wrap items-center gap-2">
            <Button
              type="submit"
              variant="primary"
              stretch="auto"
              size="sm"
              disabled={isBusy || !!commentProblem}
              label={t("lite.detail.review.request_corrections")}
            />
            <Button
              type="button"
              variant="secondary"
              stretch="auto"
              size="sm"
              disabled={isBusy}
              onClick={() => {
                setIsAsking(false);
                setComment("");
              }}
              label={t("common.cancel")}
            />
          </div>
        </form>
      )}
    </section>
  );
});
