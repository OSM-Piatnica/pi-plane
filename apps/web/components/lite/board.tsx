/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { getLiteErrorMessage } from "@/helpers/lite";
import { getLiteBoardTargetStateId, LITE_BOARD_COLUMNS } from "@/helpers/lite-board";
import { useLite } from "@/hooks/store/use-lite";
import { useProjectState } from "@/hooks/store/use-project-state";
import { LiteBoardColumn } from "./board-column";
import type { TLiteBoardMove } from "./board-card";

/**
 * The simple board: the person's work items in three columns by state group. Dropping a work item on a column,
 * or its arrow buttons, move it to the project's default state of that group.
 */
export const LiteBoard = observer(function LiteBoard(props: { workspaceSlug: string }) {
  const { workspaceSlug } = props;
  const { t } = useTranslation();
  const { boardIssues, boardColumns, moveBoardIssue } = useLite();
  const { getProjectStates, getStateById } = useProjectState();

  const move: TLiteBoardMove = (issue, columnKey) => {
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

  return (
    <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
      {LITE_BOARD_COLUMNS.map((column, columnIndex) => (
        <LiteBoardColumn
          key={column.key}
          workspaceSlug={workspaceSlug}
          columnKey={column.key}
          columnIndex={columnIndex}
          issues={boardColumns[column.key]}
          allIssues={boardIssues}
          onMove={move}
        />
      ))}
    </div>
  );
});
