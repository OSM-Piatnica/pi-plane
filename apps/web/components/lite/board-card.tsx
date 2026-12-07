/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { ChevronLeftOutline, ChevronRightOutline } from "@makeplane/propel/icons";
import { PriorityIcon, StateGroupIcon } from "@plane/blocks/icons";
import { ControlLink } from "@plane/blocks/layout";
import { useTranslation } from "@plane/i18n";
import type { TLiteBoardColumnKey, TLiteBoardIssue } from "@plane/types";
import { getLiteWorkItemPath } from "@/helpers/lite-detail";
import { LITE_BOARD_COLUMNS, LITE_BOARD_DRAG_TYPE } from "@/helpers/lite-board";
import { LITE_TOUCH_CLASS, LITE_TOUCH_SQUARE_BUTTONS_CLASS } from "@/helpers/lite-mobile";
import { useProject } from "@/hooks/store/use-project";
import { useProjectState } from "@/hooks/store/use-project-state";
import { useAppRouter } from "@/hooks/use-app-router";
import { useLocalizedDates } from "@/hooks/use-localized-dates";

export type TLiteBoardMove = (issue: TLiteBoardIssue, column: TLiteBoardColumnKey) => void;

/**
 * One card of the board. Dragging is for a mouse; the arrow buttons move it to the neighbouring column for the
 * keyboard and for touch screens, where they are 44px on a phone.
 */
export const LiteBoardCard = observer(function LiteBoardCard(props: {
  workspaceSlug: string;
  issue: TLiteBoardIssue;
  columnIndex: number;
  onMove: TLiteBoardMove;
}) {
  const { workspaceSlug, issue, columnIndex, onMove } = props;
  const { t } = useTranslation();
  const { formatDate } = useLocalizedDates();
  const router = useAppRouter();
  const { getProjectIdentifierById } = useProject();
  const { getStateById } = useProjectState();
  const identifier = getProjectIdentifierById(issue.project_id) ?? "";
  const state = getStateById(issue.state_id);
  const href = getLiteWorkItemPath(workspaceSlug, identifier, issue.sequence_id);
  const previous = LITE_BOARD_COLUMNS[columnIndex - 1];
  const next = LITE_BOARD_COLUMNS[columnIndex + 1];

  return (
    <li
      draggable
      onDragStart={(event) => {
        event.dataTransfer.setData(LITE_BOARD_DRAG_TYPE, issue.id);
        event.dataTransfer.effectAllowed = "move";
      }}
      className="flex cursor-grab flex-col gap-1 rounded-md border border-subtle bg-surface-1 p-2 active:cursor-grabbing"
    >
      <ControlLink
        href={href}
        onClick={() => router.push(href)}
        className={`flex min-w-0 items-start gap-2 focus-visible:outline-none max-md:py-1 ${LITE_TOUCH_CLASS}`}
      >
        <StateGroupIcon
          stateGroup={issue.state__group ?? "backlog"}
          color={state?.color}
          percentage={state?.order}
          className="mt-0.5 size-3.5 shrink-0"
        />
        <span className="min-w-0 text-13 break-words text-primary">
          <span className="mr-1.5 text-12 font-medium text-tertiary">{`${identifier}-${issue.sequence_id}`}</span>
          {issue.name}
        </span>
      </ControlLink>
      <div className="flex items-center justify-between gap-2">
        <div className="flex min-w-0 flex-wrap items-center gap-x-2 text-12 text-tertiary">
          {issue.priority && issue.priority !== "none" && (
            <PriorityIcon priority={issue.priority} className="size-3.5" />
          )}
          {issue.target_date && <span>{t("lite.row.due", { date: formatDate(issue.target_date) })}</span>}
        </div>
        {/* moving without dragging, for the keyboard and for touch screens */}
        <div className={`flex shrink-0 items-center max-md:gap-1 ${LITE_TOUCH_SQUARE_BUTTONS_CLASS}`}>
          {previous && (
            <IconButton
              size="sm"
              variant="ghost"
              icon={<Icon icon={ChevronLeftOutline} />}
              aria-label={t("lite.board.move_to", { column: t(`lite.board.columns.${previous.key}`) })}
              onClick={() => onMove(issue, previous.key)}
            />
          )}
          {next && (
            <IconButton
              size="sm"
              variant="ghost"
              icon={<Icon icon={ChevronRightOutline} />}
              aria-label={t("lite.board.move_to", { column: t(`lite.board.columns.${next.key}`) })}
              onClick={() => onMove(issue, next.key)}
            />
          )}
        </div>
      </div>
    </li>
  );
});
