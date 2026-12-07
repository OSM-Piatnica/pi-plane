/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import { observer } from "mobx-react";
import { useTranslation } from "@plane/i18n";
import type { TLiteBoardColumnKey, TLiteBoardIssue } from "@plane/types";
import { cn } from "@plane/utils";
import { LITE_BOARD_DONE_DAYS, LITE_BOARD_DRAG_TYPE } from "@/helpers/lite-board";
import { getLiteBoardColumnLimit, LITE_TOUCH_CLASS, limitLiteColumnIssues } from "@/helpers/lite-mobile";
import { useLitePhone } from "@/hooks/use-lite-phone";
import { LiteBoardCard } from "./board-card";
import type { TLiteBoardMove } from "./board-card";

type Props = {
  workspaceSlug: string;
  columnKey: TLiteBoardColumnKey;
  columnIndex: number;
  issues: TLiteBoardIssue[];
  /** The board's issues, to find a dropped card by id */
  allIssues: TLiteBoardIssue[] | undefined;
  onMove: TLiteBoardMove;
};

/**
 * One column of the board. It is a drop target for a mouse; on a phone the columns are stacked and a long column
 * renders only its first cards until "Show more" (`getLiteBoardColumnLimit`).
 */
export const LiteBoardColumn = observer(function LiteBoardColumn(props: Props) {
  const { workspaceSlug, columnKey, columnIndex, issues, allIssues, onMove } = props;
  const { t } = useTranslation();
  const isPhone = useLitePhone();
  const [isDropTarget, setIsDropTarget] = useState(false);
  const [isExpanded, setIsExpanded] = useState(false);
  const limit = getLiteBoardColumnLimit(isPhone);
  const { shown, hiddenCount } = limitLiteColumnIssues(issues, limit, isExpanded);
  const headingId = `lite-board-${columnKey}`;

  return (
    <section
      aria-labelledby={headingId}
      onDragOver={(event) => {
        event.preventDefault();
        event.dataTransfer.dropEffect = "move";
        setIsDropTarget(true);
      }}
      onDragLeave={() => setIsDropTarget(false)}
      onDrop={(event) => {
        event.preventDefault();
        setIsDropTarget(false);
        const issue = allIssues?.find((item) => item.id === event.dataTransfer.getData(LITE_BOARD_DRAG_TYPE));
        if (issue) onMove(issue, columnKey);
      }}
      className={cn(
        "flex min-h-24 flex-col gap-2 rounded-lg border border-subtle bg-layer-1 p-2",
        isDropTarget && "border-accent-strong"
      )}
    >
      <h2 id={headingId} className="flex items-center gap-2 px-1 text-13 font-semibold text-primary">
        {t(`lite.board.columns.${columnKey}`)}
        <span className="rounded-sm bg-layer-2 px-1.5 text-12 font-medium text-tertiary">{issues.length}</span>
      </h2>
      {columnKey === "done" && (
        <p className="px-1 text-12 text-tertiary">{t("lite.board.done_hint", { count: LITE_BOARD_DONE_DAYS })}</p>
      )}
      {issues.length === 0 ? (
        <p className="px-1 text-12 text-tertiary">{t("lite.board.empty_column")}</p>
      ) : (
        <ul className="flex flex-col gap-2">
          {shown.map((issue) => (
            <LiteBoardCard
              key={issue.id}
              workspaceSlug={workspaceSlug}
              issue={issue}
              columnIndex={columnIndex}
              onMove={onMove}
            />
          ))}
        </ul>
      )}
      {(hiddenCount > 0 || (isExpanded && issues.length > limit)) && (
        <button
          type="button"
          onClick={() => setIsExpanded(!isExpanded)}
          aria-expanded={isExpanded}
          className={cn(
            "rounded-md px-2 text-13 font-medium text-accent-primary hover:bg-layer-transparent-hover",
            LITE_TOUCH_CLASS
          )}
        >
          {isExpanded ? t("lite.board.show_fewer") : t("lite.board.show_more", { count: hiddenCount })}
        </button>
      )}
    </section>
  );
});
