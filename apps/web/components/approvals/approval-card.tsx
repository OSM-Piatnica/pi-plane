/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import Link from "next/link";
import type { TApprovalCard } from "@plane/utils";
import { getApprovalDetailPath } from "@/helpers/approvals";
import { ApprovalCardFoot, ApprovalCardMeta, ApprovalStageBadge, ApprovalThumbnail } from "./card-parts";

type Props = {
  workspaceSlug: string;
  card: TApprovalCard;
  /** In a board column the thumbnail is left out: the column is narrow and the stage is its heading */
  compact?: boolean;
};

/** One acceptance as a card: thumbnail, key, name, stage, version, steps, owners and due date */
export function ApprovalCardItem(props: Props) {
  const { workspaceSlug, card, compact = false } = props;
  return (
    <Link
      href={getApprovalDetailPath(workspaceSlug, card.projectId, card.issueId)}
      className="flex flex-col overflow-hidden rounded-md border border-subtle bg-surface-1 hover:border-strong hover:shadow-raised-100"
      data-testid="approval-card"
    >
      {!compact && <ApprovalThumbnail card={card} workspaceSlug={workspaceSlug} />}
      <div className="flex flex-col gap-2 p-3">
        <div className="flex items-center justify-between gap-2">
          <span className="text-12 font-medium text-tertiary">{card.key}</span>
          {!compact && <ApprovalStageBadge stage={card.stage} />}
        </div>
        <h3 className="line-clamp-2 text-14 font-medium text-primary">{card.name}</h3>
        <ApprovalCardMeta card={card} />
        <ApprovalCardFoot card={card} />
      </div>
    </Link>
  );
}
