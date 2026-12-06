/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useTranslation } from "@plane/i18n";
import { groupCardsByStage } from "@plane/utils";
import type { TApprovalCard } from "@plane/utils";
import { ApprovalCardItem } from "./approval-card";

type Props = {
  workspaceSlug: string;
  cards: TApprovalCard[];
  /** The size of each column among all acceptances that match, not only those loaded */
  counts: Record<string, number>;
};

/** The acceptances in a column per stage: Preparation, In review, Corrections requested, Approved */
export function ApprovalBoard(props: Props) {
  const { workspaceSlug, cards, counts } = props;
  const { t } = useTranslation();
  return (
    <div className="flex size-full gap-3 overflow-x-auto pb-2" data-testid="approval-board">
      {groupCardsByStage(cards).map((column) => (
        <section
          key={column.stage}
          aria-labelledby={`approval-column-${column.stage}`}
          className="flex w-72 shrink-0 flex-col gap-2 rounded-md bg-layer-1 p-2"
        >
          <h2
            id={`approval-column-${column.stage}`}
            className="flex items-center gap-2 px-1 text-13 font-semibold text-primary"
          >
            {t(`approvals_app.stages.${column.stage}`)}
            <span className="rounded-sm bg-layer-2 px-1.5 text-12 font-medium text-tertiary">
              {counts[column.stage] ?? column.cards.length}
            </span>
          </h2>
          <div className="flex min-h-0 flex-1 flex-col gap-2 overflow-y-auto">
            {column.cards.map((card) => (
              <ApprovalCardItem key={card.id} workspaceSlug={workspaceSlug} card={card} compact />
            ))}
          </div>
        </section>
      ))}
    </div>
  );
}
