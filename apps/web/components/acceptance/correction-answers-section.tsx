/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import { observer } from "mobx-react";
import useSWR from "swr";
// plane imports
import { setToast } from "@plane/blocks/toast";
import { Button } from "@makeplane/propel/components/button";
import { useTranslation } from "@plane/i18n";
import type { TApprovalAnswerPayload } from "@plane/types";
import { getRequestToAnswer } from "@plane/utils";
// helpers
import { getApprovalErrorMessage } from "@/helpers/approval-error";
// hooks
import { useApproval } from "@/hooks/store/use-approval";
// local imports
import { AnswerCorrectionsDialog } from "./answer-corrections-dialog";
import { CorrectionItem } from "./correction-item";

type TProps = {
  workspaceSlug: string;
  projectId: string;
  issueId: string;
  /** The version shown; its predecessor's corrections are read next to it. */
  shownNumber: number | undefined;
  /** Read again when the acceptance moves on. */
  revision: string;
  /** An owner or project admin, on the latest version of an acceptance nobody froze: may answer. */
  canAnswer: boolean;
};

/**
 * Next to a version: what was asked to be corrected on the version before it, with the owner's answer to each item
 * ("fixed" or "explained"), so the approver reads them before deciding; the owner answers here (C8b).
 */
export const CorrectionAnswersSection = observer(function CorrectionAnswersSection(props: TProps) {
  const { workspaceSlug, projectId, issueId, shownNumber, revision, canAnswer } = props;
  const { t } = useTranslation();
  const store = useApproval();
  const [isAnswering, setIsAnswering] = useState(false);
  const enabled = shownNumber !== undefined && shownNumber > 1;
  const { mutate } = useSWR(
    enabled ? `ACCEPTANCE_VERSION_${issueId}_${shownNumber}_${revision}` : null,
    () => store.fetchVersionDetail(workspaceSlug, projectId, issueId, shownNumber!),
    { revalidateOnFocus: false }
  );
  const previous = enabled ? store.getVersionDetail(issueId, shownNumber!)?.previous_corrections : null;
  const target = getRequestToAnswer(previous);
  if (!previous || !target) return null;

  const submit = async (answers: TApprovalAnswerPayload[]) => {
    try {
      await store.answerCorrections(workspaceSlug, projectId, issueId, target.id, answers);
      setToast({ type: "success", title: t("toast.success"), message: t("approval.toasts.answers_saved") });
      await mutate();
    } catch (error) {
      setToast({
        type: "error",
        title: t("toast.error"),
        message: getApprovalErrorMessage(error, t("approval.toasts.answers_failed"), t),
      });
      throw error;
    }
  };

  return (
    <div className="space-y-2" data-testid="acceptance-corrections-answers">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h4 className="text-body-sm-medium text-secondary">
          {t("approval.reasons.title", { number: previous.version })}
        </h4>
        {canAnswer && (
          <Button
            variant="secondary"
            size="sm"
            stretch="auto"
            label={t("approval.reasons.answer")}
            onClick={() => setIsAnswering(true)}
            data-testid="acceptance-answer-corrections"
          />
        )}
      </div>
      <ul className="space-y-2">
        {previous.requests.flatMap((request) =>
          request.items.map((item) => (
            <CorrectionItem key={`${request.id}:${item.annotation_id ?? "reason"}`} item={item} />
          ))
        )}
      </ul>
      {isAnswering && (
        <AnswerCorrectionsDialog request={target} onClose={() => setIsAnswering(false)} onSubmit={submit} />
      )}
    </div>
  );
});
