/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { StateGroupIcon } from "@plane/blocks/icons";
import { useTranslation } from "@plane/i18n";
import type { TIssueRelationTypes } from "@plane/types";
import { LITE_TOUCH_CLASS } from "@/helpers/lite-mobile";
import { getLiteWorkItemPath } from "@/helpers/lite-detail";
import { useIssueDetail } from "@/hooks/store/use-issue-detail";
import { useProject } from "@/hooks/store/use-project";
import { useProjectState } from "@/hooks/store/use-project-state";
import { LiteDetailLink } from "./link";

const RELATION_TYPES: TIssueRelationTypes[] = ["blocked_by", "blocking"];

/**
 * What holds the work item up ("blocked by") and what it holds up ("blocking"), read from the relations the full
 * detail loads. Lite shows no other relation type; they stay in the Projects app.
 */
export const LiteDetailRelations = observer(function LiteDetailRelations(props: {
  workspaceSlug: string;
  issueId: string;
}) {
  const { workspaceSlug, issueId } = props;
  const { t } = useTranslation();
  const {
    issue: { getIssueById },
    relation: { getRelationByIssueIdRelationType },
  } = useIssueDetail();
  const { getProjectIdentifierById } = useProject();
  const { getStateById } = useProjectState();

  const groups = RELATION_TYPES.map((type) => ({
    type,
    issues: (getRelationByIssueIdRelationType(issueId, type) ?? [])
      .map((id) => getIssueById(id))
      .filter((issue) => !!issue),
  })).filter((group) => group.issues.length > 0);
  if (groups.length === 0) return null;

  return (
    <div className="space-y-4">
      {groups.map(({ type, issues }) => (
        <section key={type} aria-labelledby={`lite-detail-${type}`} className="space-y-2">
          <h2 id={`lite-detail-${type}`} className="text-h5-medium text-primary">
            {t(`issue.relation.${type}`)}
          </h2>
          <ul className="divide-y divide-subtle rounded-md border border-subtle">
            {issues.map((issue) => {
              const identifier = getProjectIdentifierById(issue.project_id);
              const state = getStateById(issue.state_id);
              return (
                <li key={issue.id}>
                  <LiteDetailLink
                    href={getLiteWorkItemPath(workspaceSlug, identifier, issue.sequence_id)}
                    className={`flex items-center gap-2 px-3 py-2 hover:bg-layer-transparent-hover focus-visible:outline-none ${LITE_TOUCH_CLASS}`}
                  >
                    <StateGroupIcon
                      stateGroup={state?.group ?? "backlog"}
                      color={state?.color}
                      percentage={state?.order}
                      className="size-4 shrink-0"
                    />
                    <span className="min-w-0 text-13 break-words text-primary">
                      <span className="mr-1.5 text-12 font-medium text-tertiary">{`${identifier}-${issue.sequence_id}`}</span>
                      {issue.name}
                    </span>
                  </LiteDetailLink>
                </li>
              );
            })}
          </ul>
        </section>
      ))}
    </div>
  );
});
