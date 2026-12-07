/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useCallback, useState } from "react";
import { observer } from "mobx-react";
import { useParams } from "next/navigation";
import useSWR from "swr";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { AppEmptyState } from "@/components/app-rail/app-empty-state";
import { ContentWrapper } from "@/components/core/content-wrapper";
import { LiteBoard } from "@/components/lite/board";
import { LiteCalendarStrip } from "@/components/lite/calendar-strip";
import { LitePageHeader } from "@/components/lite/page-header";
import { LiteQuickAdd } from "@/components/lite/quick-add";
import { toLiteDay } from "@/helpers/lite-board";
import { useLite } from "@/hooks/store/use-lite";
import { useUser } from "@/hooks/store/user";

/** The simple board with quick add and the two-week strip (`docs/lite.md`) */
function LiteBoardPage() {
  const { t } = useTranslation();
  const { workspaceSlug } = useParams();
  const slug = workspaceSlug?.toString() ?? "";
  const { data: currentUser } = useUser();
  const userId = currentUser?.id;
  const { boardIssues, isBoardTruncated, fetchBoard } = useLite();
  const [today] = useState(() => toLiteDay(new Date()));
  const [dueDate, setDueDate] = useState("");
  const { error, mutate, isValidating } = useSWR(
    slug && userId ? `LITE_BOARD_${slug}_${userId}` : null,
    () => (userId ? fetchBoard(slug, userId, today) : undefined),
    { revalidateOnFocus: true }
  );
  const refresh = useCallback(() => void mutate(), [mutate]);

  const body = () => {
    if (!boardIssues && error) return <p className="text-13 text-danger-primary">{t("lite.home.load_error")}</p>;
    if (!boardIssues)
      return (
        <Loader className="grid grid-cols-1 gap-3 md:grid-cols-3">
          <Loader.Item height="160px" />
          <Loader.Item height="160px" />
          <Loader.Item height="160px" />
        </Loader>
      );
    return (
      <>
        {boardIssues.length === 0 && (
          <AppEmptyState
            title={t("lite.board.empty.title")}
            description={t("lite.board.empty.description")}
            withProjectsLink
          />
        )}
        <LiteBoard workspaceSlug={slug} />
        {isBoardTruncated && (
          <p className="text-12 text-tertiary">{t("lite.board.truncated", { shown: boardIssues.length })}</p>
        )}
      </>
    );
  };

  return (
    <>
      <LitePageHeader title={t("lite.board.title")} isRefreshing={isValidating} onRefresh={refresh} />
      <ContentWrapper>
        <div className="flex w-full flex-col gap-4 p-4 md:p-6">
          <LiteQuickAdd workspaceSlug={slug} today={today} dueDate={dueDate} onDueDateChange={setDueDate} />
          <LiteCalendarStrip today={today} selectedDate={dueDate} onSelectDate={setDueDate} />
          {body()}
        </div>
      </ContentWrapper>
    </>
  );
}

export default observer(LiteBoardPage);
