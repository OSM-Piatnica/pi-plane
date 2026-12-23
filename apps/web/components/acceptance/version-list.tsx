/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
// plane imports
import { Badge } from "@makeplane/propel/components/badge";
import type { BadgeVariant } from "@makeplane/propel/components/badge";
import { Button } from "@makeplane/propel/components/button";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import type { TApprovalVersionRow, TApprovalVersionRowState } from "@plane/utils";
// components
import { DocumentThumbnail, isPreviewable } from "@/components/document-viewer";
import type { TDocumentSource } from "@/components/document-viewer";
// hooks
import { useMember } from "@/hooks/store/use-member";
import { useLocalizedDates } from "@/hooks/use-localized-dates";
// local imports
import { DeleteVersionControl } from "./delete-version-control";
import { Tip } from "./tip";
import { WithdrawVersionControl } from "./withdraw-version-control";

/** Only the newest versions show a thumbnail: each one reads the whole file to draw its first page. */
export const THUMBNAIL_VERSION_LIMIT = 6;

const STATE_BADGE: Record<TApprovalVersionRowState, BadgeVariant> = {
  approved: "success",
  corrections: "danger",
  in_approval: "info",
  older: "neutral",
  withdrawn: "warning",
  removed: "danger",
};

type TProps = {
  rows: TApprovalVersionRow[];
  /** The version whose steps are shown below. */
  selectedNumber: number;
  /** The file of a version, as the viewer takes it; undefined while the document is loading. */
  getSource: (row: TApprovalVersionRow) => TDocumentSource | undefined;
  onSelect: (number: number) => void;
  onOpen: (number: number) => void;
  /** The version the person may withdraw now (the latest, while nobody has decided on it), if any (C8b). */
  withdrawableNumber?: number;
  onWithdraw?: (number: number) => Promise<void>;
  /** Removes the file of a version for good (C8d); a row says whether the person may (`canDelete`). */
  onDelete?: (number: number, reason: string) => Promise<void>;
};

/** The versions of an acceptance, newest first: thumbnail, author, date, and how far its approval went. */
export const AcceptanceVersionList = observer(function AcceptanceVersionList(props: TProps) {
  const { rows, selectedNumber, getSource, onSelect, onOpen, withdrawableNumber, onWithdraw, onDelete } = props;
  const { t } = useTranslation();
  const { getUserDetails } = useMember();
  const { formatDate, formatTime } = useLocalizedDates();

  return (
    <ul className="space-y-2" data-testid="acceptance-versions">
      {rows.map((row, index) => {
        const source = getSource(row);
        const selected = row.number === selectedNumber;
        const author = row.createdBy ? getUserDetails(row.createdBy)?.display_name : undefined;
        const isRemoved = row.state === "removed";
        const remover = row.fileRemovedBy ? getUserDetails(row.fileRemovedBy)?.display_name : undefined;
        return (
          <li
            key={row.number}
            data-testid="acceptance-version"
            className={cn(
              "flex flex-col gap-2 rounded-md border p-2",
              selected ? "border-accent-strong bg-accent-subtle" : "border-subtle"
            )}
          >
            <div className="flex items-center gap-3">
              <div className="flex size-14 shrink-0 items-center justify-center overflow-hidden rounded-sm bg-layer-1">
                {!isRemoved &&
                source &&
                index < THUMBNAIL_VERSION_LIMIT &&
                isPreviewable(source.mimeType, source.name) ? (
                  <DocumentThumbnail source={source} size={56} />
                ) : (
                  <span className="text-body-xs-medium text-tertiary">v{row.number}</span>
                )}
              </div>
              <div className="min-w-0 flex-1 space-y-0.5">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-body-sm-medium text-primary">
                    {t("approval.version_number", { number: row.number })}
                  </span>
                  <Badge variant={STATE_BADGE[row.state]} size="sm" label={t(`approval.version_state.${row.state}`)} />
                </div>
                <p className="truncate text-body-xs-regular text-secondary">
                  {[author, `${formatDate(row.createdAt)} ${formatTime(row.createdAt)}`].filter(Boolean).join(" · ")}
                </p>
                {isRemoved && row.fileRemovedAt ? (
                  <div className="text-body-xs-regular text-tertiary" data-testid="acceptance-version-removed">
                    <p>
                      {t("approval.file_removed.note", {
                        name: remover ?? "",
                        date: `${formatDate(row.fileRemovedAt)} ${formatTime(row.fileRemovedAt)}`,
                      })}
                    </p>
                    {row.fileRemovalReason && (
                      <p className="whitespace-pre-wrap">
                        {t("approval.file_removed.reason", { reason: row.fileRemovalReason })}
                      </p>
                    )}
                  </div>
                ) : null}
                {(!isRemoved || row.approvedCount > 0) && (
                  <p className="text-body-xs-regular text-tertiary">
                    {t("approval.approved_count", { approved: row.approvedCount, total: row.stepCount })}
                  </p>
                )}
              </div>
            </div>
            <div className="flex flex-wrap gap-1">
              <Tip label={t("approval.tooltips.show_steps")}>
                <Button
                  variant={selected ? "secondary" : "tertiary"}
                  size="sm"
                  stretch="auto"
                  label={t("approval.show_steps")}
                  aria-pressed={selected}
                  disabled={selected || row.state === "withdrawn" || (isRemoved && row.approvedCount === 0)}
                  onClick={() => onSelect(row.number)}
                />
              </Tip>
              {!isRemoved && (
                <Tip label={source ? t("approval.tooltips.open_version") : t("approval.tooltips.open_unavailable")}>
                  <Button
                    variant="tertiary"
                    size="sm"
                    stretch="auto"
                    label={t("approval.open_version")}
                    disabled={!source}
                    onClick={() => onOpen(row.number)}
                  />
                </Tip>
              )}
              {onWithdraw && row.number === withdrawableNumber && (
                <WithdrawVersionControl number={row.number} onWithdraw={onWithdraw} />
              )}
              {onDelete && row.canDelete && (
                <DeleteVersionControl number={row.number} needsReason={row.deleteNeedsReason} onDelete={onDelete} />
              )}
            </div>
          </li>
        );
      })}
    </ul>
  );
});
