/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import { observer } from "mobx-react";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { ChevronLeftOutline, ChevronRightOutline } from "@makeplane/propel/icons";
import { PriorityIcon, StateGroupIcon } from "@plane/blocks/icons";
import { ControlLink } from "@plane/blocks/layout";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import type { TLiteBoardColumnKey, TLiteBoardIssue } from "@plane/types";
import { cn, generateWorkItemLink } from "@plane/utils";
import { getLiteErrorMessage } from "@/helpers/lite";
import { getLiteBoardTargetStateId, LITE_BOARD_COLUMNS, LITE_BOARD_DONE_DAYS } from "@/helpers/lite-board";
import { useIssueDetail } from "@/hooks/store/use-issue-detail";
import { useLite } from "@/hooks/store/use-lite";
import { useProject } from "@/hooks/store/use-project";
import { useProjectState } from "@/hooks/store/use-project-state";
import { useLocalizedDates } from "@/hooks/use-localized-dates";

const DRAG_TYPE = "application/x-pi-plane-lite-issue";

type TMove = (issue: TLiteBoardIssue, column: TLiteBoardColumnKey) => void;

const LiteBoardCard = observer(function LiteBoardCard(props: {
  workspaceSlug: string;
  issue: TLiteBoardIssue;
  columnIndex: number;
  onMove: TMove;
}) {
  const { workspaceSlug, issue, columnIndex, onMove } = props;
  const { t } = useTranslation();
  const { formatDate } = useLocalizedDates();
  const { setPeekIssue } = useIssueDetail();
  const { getProjectIdentifierById } = useProject();
  const { getStateById } = useProjectState();
  const identifier = getProjectIdentifierById(issue.project_id) ?? "";
  const state = getStateById(issue.state_id);
  const previous = LITE_BOARD_COLUMNS[columnIndex - 1];
  const next = LITE_BOARD_COLUMNS[columnIndex + 1];

  return (
    <li
      draggable
      onDragStart={(event) => {
        event.dataTransfer.setData(DRAG_TYPE, issue.id);
        event.dataTransfer.effectAllowed = "move";
      }}
      className="flex cursor-grab flex-col gap-1 rounded-md border border-subtle bg-surface-1 p-2 active:cursor-grabbing"
    >
      <ControlLink
        href={generateWorkItemLink({
          workspaceSlug,
          projectId: issue.project_id,
          issueId: issue.id,
          projectIdentifier: identifier,
          sequenceId: issue.sequence_id,
        })}
        target="_blank"
        onClick={() => setPeekIssue({ workspaceSlug, projectId: issue.project_id, issueId: issue.id })}
        className="flex min-w-0 items-start gap-2 focus-visible:outline-none"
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
        <div className="flex min-w-0 items-center gap-2 text-12 text-tertiary">
          {issue.priority && issue.priority !== "none" && (
            <PriorityIcon priority={issue.priority} className="size-3.5" />
          )}
          {issue.target_date && <span>{t("lite.row.due", { date: formatDate(issue.target_date) })}</span>}
        </div>
        {/* moving without dragging, for the keyboard and for touch screens */}
        <div className="flex shrink-0 items-center">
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

/**
 * The simple board: the person's work items in three columns by state group. Dropping a work item on a column,
 * or its arrow buttons, move it to the project's default state of that group.
 */
export const LiteBoard = observer(function LiteBoard(props: { workspaceSlug: string }) {
  const { workspaceSlug } = props;
  const { t } = useTranslation();
  const { boardIssues, boardColumns, moveBoardIssue } = useLite();
  const { getProjectStates, getStateById } = useProjectState();
  const [dropTarget, setDropTarget] = useState<TLiteBoardColumnKey | undefined>(undefined);

  const move: TMove = (issue, columnKey) => {
    const columnLabel = t(`lite.board.columns.${columnKey}`);
    const stateId = getLiteBoardTargetStateId(getProjectStates(issue.project_id), columnKey);
    const group = getStateById(stateId)?.group;
    if (!stateId || !group) {
      setToast({ type: "error", title: t("toast.error"), message: t("lite.board.no_state", { column: columnLabel }) });
      return;
    }
    moveBoardIssue(workspaceSlug, issue.id, stateId, group).catch((error: unknown) =>
      setToast({
        type: "error",
        title: t("lite.board.move_error"),
        message: getLiteErrorMessage(error, t("lite.board.move_error")),
      })
    );
  };

  const onDrop = (event: React.DragEvent, columnKey: TLiteBoardColumnKey) => {
    event.preventDefault();
    setDropTarget(undefined);
    const issue = boardIssues?.find((item) => item.id === event.dataTransfer.getData(DRAG_TYPE));
    if (issue) move(issue, columnKey);
  };

  return (
    <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
      {LITE_BOARD_COLUMNS.map((column, columnIndex) => {
        const issues = boardColumns[column.key];
        const headingId = `lite-board-${column.key}`;
        return (
          <section
            key={column.key}
            aria-labelledby={headingId}
            onDragOver={(event) => {
              event.preventDefault();
              event.dataTransfer.dropEffect = "move";
              if (dropTarget !== column.key) setDropTarget(column.key);
            }}
            onDragLeave={() => setDropTarget(undefined)}
            onDrop={(event) => onDrop(event, column.key)}
            className={cn(
              "flex min-h-24 flex-col gap-2 rounded-lg border border-subtle bg-layer-1 p-2",
              dropTarget === column.key && "border-accent-strong"
            )}
          >
            <h2 id={headingId} className="flex items-center gap-2 px-1 text-13 font-semibold text-primary">
              {t(`lite.board.columns.${column.key}`)}
              <span className="rounded-sm bg-layer-2 px-1.5 text-12 font-medium text-tertiary">{issues.length}</span>
            </h2>
            {column.key === "done" && (
              <p className="px-1 text-12 text-tertiary">{t("lite.board.done_hint", { count: LITE_BOARD_DONE_DAYS })}</p>
            )}
            {issues.length === 0 ? (
              <p className="px-1 text-12 text-tertiary">{t("lite.board.empty_column")}</p>
            ) : (
              <ul className="flex flex-col gap-2">
                {issues.map((issue) => (
                  <LiteBoardCard
                    key={issue.id}
                    workspaceSlug={workspaceSlug}
                    issue={issue}
                    columnIndex={columnIndex}
                    onMove={move}
                  />
                ))}
              </ul>
            )}
          </section>
        );
      })}
    </div>
  );
});
