/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { getLiteErrorMessage } from "@/helpers/lite";
import { useIssueDetail } from "@/hooks/store/use-issue-detail";
import { useLite } from "@/hooks/store/use-lite";

type TArgs = {
  workspaceSlug: string;
  projectId: string;
  /** The review work item */
  issueId: string;
  /** The acceptance's work item, the parent of the review */
  acceptanceIssueId: string;
};

/**
 * The state of deciding a review: whether the corrections form is open, its comment, and `decide`, which runs an
 * approval call and then shows the result. After a decision the review work item is loaded again, because the engine
 * moves it; after a refusal the acceptance is loaded again, because a refusal usually means it moved on.
 */
export function useLiteReviewDecide(args: TArgs) {
  const { workspaceSlug, projectId, issueId, acceptanceIssueId } = args;
  const { t } = useTranslation();
  const { fetchIssue } = useIssueDetail();
  const { fetchApproval } = useLite();
  const [isAsking, setIsAsking] = useState(false);
  const [comment, setComment] = useState("");
  const [isBusy, setIsBusy] = useState(false);

  const stopAsking = () => {
    setIsAsking(false);
    setComment("");
  };

  const decide = async (action: () => Promise<void>, successKey: string) => {
    setIsBusy(true);
    try {
      await action();
      setToast({ type: "success", title: t("common.success"), message: t(successKey) });
      stopAsking();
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

  return { isAsking, setIsAsking, comment, setComment, isBusy, decide, stopAsking };
}
