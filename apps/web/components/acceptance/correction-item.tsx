/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
// plane imports
import { Badge } from "@makeplane/propel/components/badge";
import { useTranslation } from "@plane/i18n";
import type { TApprovalCorrectionItem } from "@plane/types";
// hooks
import { useMember } from "@/hooks/store/use-member";

type TProps = {
  item: TApprovalCorrectionItem;
};

/** What was asked to be corrected: the reason or the remark, who wrote it, and the owner's answer to it (C8b). */
export const CorrectionItem = observer(function CorrectionItem(props: TProps) {
  const { item } = props;
  const { t } = useTranslation();
  const { getUserDetails } = useMember();
  const author = item.author ? getUserDetails(item.author)?.display_name : undefined;
  const answeredBy = item.answer?.answered_by ? getUserDetails(item.answer.answered_by)?.display_name : undefined;
  const label =
    item.kind === "remark" ? t("approval.reasons.remark", { page: item.page ?? 1 }) : t("approval.reasons.reason");

  return (
    <li className="space-y-1 rounded-md border border-subtle p-2" data-testid="acceptance-correction-item">
      <p className="text-12 text-tertiary">{[label, author].filter(Boolean).join(" · ")}</p>
      <p className="text-body-xs-regular whitespace-pre-wrap text-primary">{item.body}</p>
      {item.answer ? (
        <div className="flex flex-wrap items-start gap-2 border-l-2 border-subtle pl-2">
          <Badge
            variant={item.answer.outcome === "fixed" ? "success" : "info"}
            size="sm"
            label={t(`approval.reasons.${item.answer.outcome}`)}
          />
          <p className="min-w-0 flex-1 text-body-xs-regular whitespace-pre-wrap text-secondary">
            {item.answer.text}
            {answeredBy ? (
              <span className="text-tertiary">{item.answer.text ? ` · ${answeredBy}` : answeredBy}</span>
            ) : null}
          </p>
        </div>
      ) : (
        <p className="text-12 text-tertiary">{t("approval.reasons.waiting")}</p>
      )}
    </li>
  );
});
