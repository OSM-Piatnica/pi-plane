/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { Button } from "@makeplane/propel/components/button";
import { MembersOutline, StateOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import type { TIssueOperations } from "@/components/issues/issue-detail";
import { SidebarPropertyListItem } from "@/components/common/layout/sidebar/property-list-item";
import { MemberSelect } from "@/components/dropdowns/member/member-select";
import { StateSelect } from "@/components/dropdowns/state/state-select";
import { WorkItemPlanningDates } from "@/components/issues/work-item-planning-dates";
import { useIssueDetail } from "@/hooks/store/use-issue-detail";
import { useProjectState } from "@/hooks/store/use-project-state";
import { LITE_TOUCH_BUTTONS_CLASS } from "@/helpers/lite-mobile";
import { useUser } from "@/hooks/store/user";

type Props = {
  workspaceSlug: string;
  projectId: string;
  issueId: string;
  issueOperations: TIssueOperations;
  /** The person may not edit the work item at all */
  disabled: boolean;
  /** The state is moved by the acceptance engine (approval and review work items), not by hand */
  isStateManaged: boolean;
};

/**
 * State, assignee and dates, the properties Lite offers. The state select offers the project's states, grouped by
 * state group like the board's columns, and only those the project's workflow allows. The dates are those of the
 * full detail (date modes, duration, the server's relation checks and their notices).
 */
export const LiteDetailProperties = observer(function LiteDetailProperties(props: Props) {
  const { workspaceSlug, projectId, issueId, issueOperations, disabled, isStateManaged } = props;
  const { t } = useTranslation();
  const { data: currentUser } = useUser();
  const {
    issue: { getIssueById },
  } = useIssueDetail();
  const { getStateById } = useProjectState();
  const issue = getIssueById(issueId);
  if (!issue) return null;

  const assigneeIds = issue.assignee_ids ?? [];
  const userId = currentUser?.id;
  const canAssignToMe = !disabled && !!userId && !assigneeIds.includes(userId);

  // on a phone every control here, the selects and date buttons included, is 44px high
  return (
    <div className={`space-y-3 ${LITE_TOUCH_BUTTONS_CLASS}`}>
      <SidebarPropertyListItem icon={StateOutline} label={t("common.state")}>
        <StateSelect
          testId="lite-detail-state-select"
          value={issue.state_id}
          onChange={(stateId) => issueOperations.update(workspaceSlug, projectId, issueId, { state_id: stateId })}
          projectId={projectId}
          issueId={issueId}
          filterAvailableStateIds
          disabled={disabled || isStateManaged}
          variant="select-ghost-md"
          tooltip
        />
      </SidebarPropertyListItem>

      <SidebarPropertyListItem icon={MembersOutline} label={t("common.assignees")}>
        <div className="flex flex-wrap items-center gap-2">
          <MemberSelect
            testId="lite-detail-assignee-select"
            value={assigneeIds}
            onChange={(ids) => issueOperations.update(workspaceSlug, projectId, issueId, { assignee_ids: ids })}
            disabled={disabled}
            projectId={projectId}
            placeholder={t("issue.add.assignee")}
            multiple
            variant="select-ghost-md"
            showLabel={assigneeIds.length <= 1}
            tooltip={{ heading: t("common.assignees") }}
          />
          {canAssignToMe && userId && (
            <Button
              variant="secondary"
              stretch="auto"
              size="sm"
              onClick={() =>
                issueOperations.update(workspaceSlug, projectId, issueId, { assignee_ids: [...assigneeIds, userId] })
              }
              label={t("lite.detail.assign_to_me")}
            />
          )}
        </div>
      </SidebarPropertyListItem>

      <WorkItemPlanningDates
        issue={issue}
        projectId={projectId}
        stateGroup={getStateById(issue.state_id)?.group}
        disabled={disabled}
        onUpdate={(data) => issueOperations.update(workspaceSlug, projectId, issueId, data)}
      />
    </div>
  );
});
