/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useEffect, useRef, useState } from "react";
import { observer } from "mobx-react";
import { Badge } from "@makeplane/propel/components/badge";
import type { BadgeVariant } from "@makeplane/propel/components/badge";
import { useTranslation } from "@plane/i18n";
import type { TApprovalStatus } from "@plane/types";
import { cn } from "@plane/utils";
import type { TApprovalCard } from "@plane/utils";
import { ButtonAvatars } from "@/components/dropdowns/member/avatar";
import { DocumentThumbnail } from "@/components/document-viewer";
import { getDocumentVersionSource } from "@/helpers/document-source";
import { useLocalizedDates } from "@/hooks/use-localized-dates";

const STAGE_BADGE: Record<TApprovalStatus, BadgeVariant> = {
  preparation: "neutral",
  in_approval: "info",
  corrections_requested: "danger",
  approved: "success",
};

/** The stage of an acceptance: Preparation, In review, Corrections requested, Approved */
export function ApprovalStageBadge(props: { stage: TApprovalStatus }) {
  const { t } = useTranslation();
  return <Badge variant={STAGE_BADGE[props.stage]} size="sm" label={t(`approvals_app.stages.${props.stage}`)} />;
}

/** The first page of the latest version, drawn only when the card comes into view: each one reads its whole file */
export function ApprovalThumbnail(props: { card: TApprovalCard; workspaceSlug: string; size?: number }) {
  const { card, workspaceSlug, size = 160 } = props;
  const ref = useRef<HTMLDivElement>(null);
  const [isVisible, setIsVisible] = useState(false);

  useEffect(() => {
    const element = ref.current;
    if (!element || isVisible) return;
    const intersection = new IntersectionObserver((entries) => {
      if (entries.some((entry) => entry.isIntersecting)) setIsVisible(true);
    });
    intersection.observe(element);
    return () => intersection.disconnect();
  }, [isVisible]);

  const { document } = card;
  return (
    <div ref={ref} className="flex h-40 items-center justify-center bg-layer-1">
      {isVisible && document && document.version_number !== null ? (
        <DocumentThumbnail
          size={size}
          source={getDocumentVersionSource({
            version: {
              workspaceSlug,
              projectId: card.projectId,
              documentId: document.id,
              number: document.version_number,
            },
            name: document.name,
            mimeType: document.mime_type,
          })}
        />
      ) : null}
    </div>
  );
}

/** Version, steps approved and, for the person's own turn, a note: the line under the name of a card */
export function ApprovalCardMeta(props: { card: TApprovalCard }) {
  const { card } = props;
  const { t } = useTranslation();
  return (
    <p className="flex flex-wrap items-center gap-x-2 text-12 text-tertiary">
      <span>
        {card.version === null ? t("approvals_app.card.no_version") : t("approvals_app.card.version", { number: card.version })}
      </span>
      {card.totalSteps > 0 && (
        <span>{t("approvals_app.card.steps", { approved: card.approvedSteps, total: card.totalSteps })}</span>
      )}
      {card.waitingForMe && <span className="font-medium text-accent-primary">{t("approvals_app.card.waiting_for_you")}</span>}
    </p>
  );
}

/** The owners and the due date, in red when the acceptance is late: the foot of a card */
export const ApprovalCardFoot = observer(function ApprovalCardFoot(props: { card: TApprovalCard }) {
  const { card } = props;
  const { t } = useTranslation();
  const { formatDate } = useLocalizedDates();
  return (
    <div className="flex items-center justify-between gap-2">
      {card.ownerIds.length > 0 ? (
        <ButtonAvatars showTooltip userIds={card.ownerIds} />
      ) : (
        <span className="text-12 text-placeholder">{t("approvals_app.card.no_owner")}</span>
      )}
      <span className={cn("text-12", card.isOverdue ? "font-medium text-danger-primary" : "text-tertiary")}>
        {card.dueDate ? formatDate(card.dueDate) : t("approvals_app.card.no_due_date")}
      </span>
    </div>
  );
});
