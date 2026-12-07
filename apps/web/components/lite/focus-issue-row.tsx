/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { PriorityIcon, StateGroupIcon } from "@plane/blocks/icons";
import { ControlLink } from "@plane/blocks/layout";
import { useTranslation } from "@plane/i18n";
import type { TFocusIssue, TFocusLink } from "@plane/types";
import { cn } from "@plane/utils";
import { getFocusIssueKey } from "@/helpers/lite";
import { getLiteWorkItemPath } from "@/helpers/lite-detail";
import { LITE_TOUCH_CLASS } from "@/helpers/lite-mobile";
import type { TLiteHomeRow, TLiteHomeSectionKey } from "@/helpers/lite";
import { useMember } from "@/hooks/store/use-member";
import { useProjectState } from "@/hooks/store/use-project-state";
import { useAppRouter } from "@/hooks/use-app-router";
import { useLocalizedDates } from "@/hooks/use-localized-dates";

type Props = {
  workspaceSlug: string;
  sectionKey: TLiteHomeSectionKey;
  row: TLiteHomeRow;
};

/** Display names of the people a work item is assigned to; groups are left out */
const useAssigneeNames = () => {
  const { getUserDetails } = useMember();
  return (issue: TFocusIssue) =>
    issue.assignee_ids
      .map((id) => getUserDetails(id)?.display_name)
      .filter((name): name is string => !!name)
      .join(", ");
};

function LinkLine(props: { label: string; link: TFocusLink; who: string }) {
  const { label, link, who } = props;
  return (
    <span className="min-w-0 truncate max-md:break-words max-md:whitespace-normal">
      {label} <span className="font-medium text-secondary">{getFocusIssueKey(link.issue)}</span> {link.issue.name}
      {who && <span className="text-placeholder"> ({who})</span>}
    </span>
  );
}

/** The lines under a work item's name: what it waits for, who waits for it, when it starts or finishes */
const FocusRowDetails = observer(function FocusRowDetails(props: {
  sectionKey: TLiteHomeSectionKey;
  row: TLiteHomeRow;
}) {
  const { sectionKey, row } = props;
  const { issue } = row;
  const { t } = useTranslation();
  const { formatDate } = useLocalizedDates();
  const assigneeNames = useAssigneeNames();

  const lines: Record<TLiteHomeSectionKey, () => React.ReactNode[]> = {
    now: () =>
      row.startsLater && issue.start_date
        ? [<span key="starts">{t("lite.row.starts", { date: formatDate(issue.start_date) })}</span>]
        : [],
    waiting_on_others: () =>
      row.links.map((link) => (
        <LinkLine
          key={link.issue.id}
          label={t(link.holds === "finish" ? "lite.row.finish_waits_for" : "lite.row.waits_for")}
          link={link}
          who={assigneeNames(link.issue)}
        />
      )),
    waiting_on_me: () => {
      const who = assigneeNames(issue);
      return [
        who ? <span key="who">{t("lite.row.for_person", { name: who })}</span> : null,
        ...row.links.map((link) => (
          <LinkLine key={link.issue.id} label={t("lite.row.held_up_by_mine")} link={link} who="" />
        )),
      ];
    },
    to_approve: () => [],
    overdue: () =>
      row.overdue.includes("finish") && issue.finish_date
        ? [
            <span key="finish" className="text-danger-primary">
              {t("lite.row.planned_finish", { date: formatDate(issue.finish_date) })}
            </span>,
          ]
        : [],
  };
  const details = lines[sectionKey]().filter(Boolean);
  if (row.hiddenLinkCount > 0)
    details.push(<span key="hidden">{t("lite.row.hidden_links", { count: row.hiddenLinkCount })}</span>);
  if (details.length === 0) return null;
  return <div className="flex min-w-0 flex-col text-12 text-tertiary">{details}</div>;
});

/**
 * One work item on the Lite home. A click opens its simple detail (`/my-tasks/<KEY>-<n>/`); Ctrl or Cmd and click
 * opens it in a new tab.
 */
export const FocusIssueRow = observer(function FocusIssueRow(props: Props) {
  const { workspaceSlug, sectionKey, row } = props;
  const { issue } = row;
  const { t } = useTranslation();
  const { formatDate } = useLocalizedDates();
  const router = useAppRouter();
  const { getStateById } = useProjectState();
  const state = getStateById(issue.state_id);

  const href = getLiteWorkItemPath(workspaceSlug, issue.project_identifier, issue.sequence_id);

  const isDueOverdue = sectionKey === "overdue" && row.overdue.includes("due");

  return (
    <li className="border-b border-subtle last:border-b-0">
      <ControlLink
        href={href}
        onClick={() => router.push(href)}
        className={cn(
          "flex w-full flex-wrap items-start gap-x-3 gap-y-1 px-3 py-2.5 hover:bg-layer-transparent-hover focus-visible:bg-layer-transparent-hover focus-visible:outline-none",
          LITE_TOUCH_CLASS
        )}
      >
        <StateGroupIcon
          stateGroup={issue.state_group}
          color={state?.color}
          percentage={state?.order}
          className="mt-0.5 size-4 shrink-0"
        />
        <div className="flex min-w-0 flex-1 basis-0 flex-col gap-0.5 max-md:basis-[calc(100%-2rem)]">
          <div className="flex min-w-0 flex-wrap items-baseline gap-x-2">
            <span className="shrink-0 text-12 font-medium text-tertiary">{getFocusIssueKey(issue)}</span>
            <span className="min-w-0 text-13 break-words text-primary">{issue.name}</span>
          </div>
          <FocusRowDetails sectionKey={sectionKey} row={row} />
        </div>
        <div className="flex shrink-0 items-center gap-2 max-md:basis-full max-md:pl-7">
          {issue.priority && issue.priority !== "none" && (
            <PriorityIcon priority={issue.priority} className="size-3.5" />
          )}
          {issue.target_date && (
            <span className={cn("text-12 whitespace-nowrap text-tertiary", isDueOverdue && "text-danger-primary")}>
              {t("lite.row.due", { date: formatDate(issue.target_date) })}
            </span>
          )}
        </div>
      </ControlLink>
    </li>
  );
});
