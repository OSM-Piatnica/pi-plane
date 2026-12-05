/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { getLiteErrorMessage } from "@/helpers/lite";
import { getLiteReviewDecision } from "@/helpers/lite-detail";
import { LITE_TOUCH_BUTTONS_CLASS } from "@/helpers/lite-mobile";
import { useLite } from "@/hooks/store/use-lite";
import { useUser } from "@/hooks/store/user";
import { LiteCorrectionsForm } from "./corrections-form";
import { LiteReviewSummary } from "./review-summary";
import { useLiteReviewDecide } from "./use-review-decide";

type Props = {
  workspaceSlug: string;
  projectId: string;
  /** The review work item */
  issueId: string;
  /** The acceptance's work item, the parent of the review */
  acceptanceIssueId: string;
};

type TActionsProps = {
  canApprove: boolean;
  canRequestCorrections: boolean;
  isBusy: boolean;
  onApprove: () => void;
  onAskCorrections: () => void;
  /**
   * "inline" sits in the review's card and is the only one on a larger screen. "bar" is the phone's: it sticks to the
   * bottom of the page so the decision stays reachable however far the person has scrolled, and is hidden on a
   * larger screen.
   */
  placement: "inline" | "bar";
};

/** "Approve" and "Request corrections", each only for the person who may use it */
function LiteReviewActions(props: TActionsProps) {
  const { canApprove, canRequestCorrections, isBusy, onApprove, onAskCorrections, placement } = props;
  const { t } = useTranslation();

  return (
    <div
      className={cn(
        "flex flex-wrap gap-2",
        LITE_TOUCH_BUTTONS_CLASS,
        "max-md:[&_button]:flex-1",
        placement === "inline" && "max-md:hidden",
        placement === "bar" &&
          "sticky bottom-0 z-10 order-last -mx-4 -mb-4 gap-2 border-t border-subtle bg-surface-1 p-3 pb-[max(0.75rem,env(safe-area-inset-bottom))] group-has-[:is(textarea,input,[contenteditable=true]):focus]/detail:hidden md:hidden"
      )}
    >
      {canApprove && (
        <Button variant="primary" stretch="auto" size="sm" disabled={isBusy} onClick={onApprove} label={t("approve")} />
      )}
      {canRequestCorrections && (
        <Button
          variant="secondary"
          stretch="auto"
          size="sm"
          disabled={isBusy}
          onClick={onAskCorrections}
          label={t("lite.detail.review.request_corrections")}
        />
      )}
    </div>
  );
}

/**
 * The decision of a review work item, one step of an acceptance (`docs/acceptance.md`): the step, its status, and
 * for its approver "Approve" and "Request corrections" (with a required comment). The calls are the approval
 * endpoints of the acceptance; the full acceptance panel (versions, workflow, history) is in the Projects app.
 */
export const LiteReviewDecision = observer(function LiteReviewDecision(props: Props) {
  const { workspaceSlug, projectId, issueId, acceptanceIssueId } = props;
  const { t } = useTranslation();
  const { data: currentUser } = useUser();
  const { getApproval, fetchApproval, approveStep, requestCorrections } = useLite();
  const { isAsking, setIsAsking, comment, setComment, isBusy, decide, stopAsking } = useLiteReviewDecide({
    workspaceSlug,
    projectId,
    issueId,
    acceptanceIssueId,
  });

  const { error } = useSWR(["lite-approval", workspaceSlug, projectId, acceptanceIssueId], () =>
    fetchApproval(workspaceSlug, projectId, acceptanceIssueId)
  );
  const decision = getLiteReviewDecision(getApproval(acceptanceIssueId), issueId, currentUser?.id);

  if (!decision) {
    return error ? (
      <p className="text-13 text-danger-primary">{getLiteErrorMessage(error, t("lite.detail.review.load_error"))}</p>
    ) : null;
  }

  const { step } = decision;
  const hasActions = decision.canApprove || decision.canRequestCorrections;

  const actions = (placement: "inline" | "bar") => (
    <LiteReviewActions
      canApprove={decision.canApprove}
      canRequestCorrections={decision.canRequestCorrections}
      isBusy={isBusy}
      onApprove={() =>
        void decide(
          () => approveStep(workspaceSlug, projectId, acceptanceIssueId, step.id),
          "lite.detail.review.approved_toast"
        )
      }
      onAskCorrections={() => setIsAsking(true)}
      placement={placement}
    />
  );

  return (
    <>
      <section
        aria-labelledby="lite-detail-review"
        className="space-y-3 rounded-md border border-subtle bg-layer-1 p-3"
      >
        <LiteReviewSummary workspaceSlug={workspaceSlug} step={step} acceptanceIssueId={acceptanceIssueId} />
        {hasActions && !isAsking && actions("inline")}
        {isAsking && (
          <LiteCorrectionsForm
            comment={comment}
            onChange={setComment}
            isBusy={isBusy}
            onSubmit={() =>
              void decide(
                () => requestCorrections(workspaceSlug, projectId, acceptanceIssueId, comment),
                "lite.detail.review.corrections_toast"
              )
            }
            onCancel={stopAsking}
          />
        )}
      </section>
      {hasActions && !isAsking && actions("bar")}
    </>
  );
});
