/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { useTranslation } from "@plane/i18n";
import { EIssueServiceType } from "@plane/types";
import { cn, getIssueTypeKind, isSystemManagedKind } from "@plane/utils";
import { useSubIssueOperations } from "@/components/issues/issue-detail-widgets/sub-issues/helper";
import { LITE_TOUCH_CLASS } from "@/helpers/lite-mobile";
import { getLiteChecklistProgress, getLiteChecklistStateId, getLiteWorkItemPath } from "@/helpers/lite-detail";
import { useIssueDetail } from "@/hooks/store/use-issue-detail";
import { useProject } from "@/hooks/store/use-project";
import { useProjectState } from "@/hooks/store/use-project-state";
import { useWorkspaceIssueTypes } from "@/hooks/use-workspace-issue-types";
import { LiteDetailLink } from "./link";

type Props = {
  workspaceSlug: string;
  projectId: string;
  parentIssueId: string;
  disabled: boolean;
};

/**
 * The sub-items of a work item as a checklist. A box moves a sub-item to the project's default state of the
 * board's Done column, or back to that of To do; the server's rules (workflow, dates) apply as in the Projects app.
 * Sub-items driven by an acceptance (review work items) cannot be ticked by hand.
 */
export const LiteDetailChecklist = observer(function LiteDetailChecklist(props: Props) {
  const { workspaceSlug, projectId, parentIssueId, disabled } = props;
  const { t } = useTranslation();
  const {
    issue: { getIssueById },
    subIssues: { subIssuesByIssueId },
  } = useIssueDetail(EIssueServiceType.ISSUES);
  const { getProjectIdentifierById } = useProject();
  const { getStateById, getProjectStates } = useProjectState();
  const { typeMap } = useWorkspaceIssueTypes(workspaceSlug);
  const { updateSubIssue } = useSubIssueOperations(EIssueServiceType.ISSUES);

  const subIssues = (subIssuesByIssueId(parentIssueId) ?? [])
    .map((id) => getIssueById(id))
    .filter((issue) => !!issue)
    .toSorted((a, b) => a.sort_order - b.sort_order);
  if (subIssues.length === 0) return null;

  const groups = subIssues.map((issue) => getStateById(issue.state_id)?.group);
  const progress = getLiteChecklistProgress(groups);

  return (
    <section aria-labelledby="lite-detail-checklist" className="space-y-2">
      <h2 id="lite-detail-checklist" className="flex items-baseline gap-2 text-h5-medium text-primary">
        {t("common.sub_work_items")}
        <span className="font-normal text-13 text-tertiary">
          {t("lite.detail.checklist_progress", { done: progress.done, total: progress.total })}
        </span>
      </h2>
      <ul className="divide-y divide-subtle rounded-md border border-subtle">
        {subIssues.map((subIssue, index) => {
          const group = groups[index];
          const isTicked = group === "completed";
          const isManaged = isSystemManagedKind(
            getIssueTypeKind(subIssue.type_id ? typeMap[subIssue.type_id] : undefined)
          );
          const identifier = getProjectIdentifierById(subIssue.project_id);
          return (
            <li key={subIssue.id} className={cn("flex items-center gap-3 px-3 py-2", LITE_TOUCH_CLASS)}>
              <input
                type="checkbox"
                checked={isTicked}
                disabled={disabled || isManaged || group === "cancelled"}
                aria-label={subIssue.name}
                className="size-4 shrink-0 accent-[var(--background-color-accent-primary)] max-md:size-6"
                onChange={() => {
                  const stateId = getLiteChecklistStateId(getProjectStates(subIssue.project_id), !isTicked);
                  if (!stateId) return;
                  void updateSubIssue(
                    workspaceSlug,
                    subIssue.project_id ?? projectId,
                    parentIssueId,
                    subIssue.id,
                    { state_id: stateId },
                    { state_id: subIssue.state_id }
                  );
                }}
              />
              <LiteDetailLink
                href={getLiteWorkItemPath(workspaceSlug, identifier, subIssue.sequence_id)}
                className={cn(
                  "min-w-0 flex-1 text-13 break-words text-primary",
                  isTicked && "text-tertiary line-through"
                )}
              >
                <span className="mr-1.5 text-12 font-medium text-tertiary">{`${identifier}-${subIssue.sequence_id}`}</span>
                {subIssue.name}
              </LiteDetailLink>
            </li>
          );
        })}
      </ul>
    </section>
  );
});
