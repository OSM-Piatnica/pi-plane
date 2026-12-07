/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import Link from "next/link";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import type { TApprovalCard } from "@plane/utils";
import { ButtonAvatars } from "@/components/dropdowns/member/avatar";
import { getApprovalDetailPath } from "@/helpers/approvals";
import { useLocalizedDates } from "@/hooks/use-localized-dates";
import { ApprovalStageBadge } from "./card-parts";

const COLUMNS = ["name", "stage", "version", "steps", "due_date", "owner"] as const;

const TableRow = observer(function TableRow(props: { workspaceSlug: string; card: TApprovalCard }) {
  const { workspaceSlug, card } = props;
  const { t } = useTranslation();
  const { formatDate } = useLocalizedDates();
  const href = getApprovalDetailPath(workspaceSlug, card.projectId, card.issueId);
  return (
    <tr className="border-t border-subtle hover:bg-layer-1" data-testid="approval-row">
      <td className="max-w-80 px-3 py-2">
        <Link href={href} className="flex flex-col">
          <span className="text-12 text-tertiary">{card.key}</span>
          <span className="truncate text-13 font-medium text-primary">{card.name}</span>
        </Link>
      </td>
      <td className="px-3 py-2">
        <ApprovalStageBadge stage={card.stage} />
      </td>
      <td className="px-3 py-2 text-13 text-secondary">{card.version ?? ""}</td>
      <td className="px-3 py-2 text-13 text-secondary">
        {t("approvals_app.card.steps", { approved: card.approvedSteps, total: card.totalSteps })}
      </td>
      <td className={cn("px-3 py-2 text-13", card.isOverdue ? "font-medium text-danger-primary" : "text-secondary")}>
        {card.dueDate ? formatDate(card.dueDate) : ""}
      </td>
      <td className="px-3 py-2">{card.ownerIds.length > 0 && <ButtonAvatars showTooltip userIds={card.ownerIds} />}</td>
    </tr>
  );
});

/** The acceptances as a table: key and name, stage, version, steps approved, due date and owners */
export function ApprovalTable(props: { workspaceSlug: string; cards: TApprovalCard[] }) {
  const { workspaceSlug, cards } = props;
  const { t } = useTranslation();
  return (
    <div className="overflow-x-auto rounded-md border border-subtle">
      <table className="w-full min-w-176 text-left">
        <thead className="bg-layer-1">
          <tr>
            {COLUMNS.map((column) => (
              <th key={column} scope="col" className="px-3 py-2 text-12 font-medium text-tertiary">
                {t(`approvals_app.table.${column}`)}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {cards.map((card) => (
            <TableRow key={card.id} workspaceSlug={workspaceSlug} card={card} />
          ))}
        </tbody>
      </table>
    </div>
  );
}
