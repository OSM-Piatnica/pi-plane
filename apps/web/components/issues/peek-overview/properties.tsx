/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * Modified by Okręgowa Spółdzielnia Mleczarska w Piątnicy in 2026.
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
// i18n
import { useTranslation } from "@plane/i18n";
// ui icons
import {
  CyclesOutline,
  EstimateOutline,
  LabelsOutline,
  MembersOutline,
  ModuleOutline,
  ParentOutline,
  PriorityOutline,
  StateOutline,
  UserOutline,
} from "@makeplane/propel/icons";
// components
import { useIsSystemManagedWorkItem } from "@/components/acceptance";
import { EstimateSelect } from "@/components/dropdowns/estimate/estimate-select";
import { ButtonAvatars } from "@/components/dropdowns/member/avatar";
import { WorkItemPlanningDates } from "@/components/issues/work-item-planning-dates";
import { MemberSelect } from "@/components/dropdowns/member/member-select";
import { PrioritySelect } from "@/components/dropdowns/priority/priority-select";
import { StateSelect } from "@/components/dropdowns/state/state-select";
import { CollapsiblePropertyList } from "@/components/common/layout/sidebar/collapsible-property-list";
import { SidebarPropertyListItem } from "@/components/common/layout/sidebar/property-list-item";
// helpers
import { useIssueDetail } from "@/hooks/store/use-issue-detail";
import { useMember } from "@/hooks/store/use-member";
import { useProject } from "@/hooks/store/use-project";
import { useProjectState } from "@/hooks/store/use-project-state";
import type { TIssueOperations } from "../issue-detail";
import { IssueCycleSelect } from "../issue-detail/cycle-select";
import { IssueLabel } from "../issue-detail/label";
import { IssueModuleSelect } from "../issue-detail/module-select";
import { WorkItemAdditionalSidebarProperties } from "@/components/issues/issue-details/additional-properties";
import { IssueParentSelectRoot } from "@/components/issues/issue-details/parent-select-root";
import { TransferHopInfo } from "@/components/issues/issue-details/sidebar/transfer-hop-info";
import { IssueRaciSection } from "@/components/issues/raci/raci-section";
import { IssueWorklogProperty } from "@/components/issues/worklog/property";

interface IPeekOverviewProperties {
  workspaceSlug: string;
  projectId: string;
  issueId: string;
  disabled: boolean;
  issueOperations: TIssueOperations;
}

export const PeekOverviewProperties = observer(function PeekOverviewProperties(props: IPeekOverviewProperties) {
  const { workspaceSlug, projectId, issueId, issueOperations, disabled } = props;
  const { t } = useTranslation();
  // store hooks
  const { getProjectById } = useProject();
  const {
    issue: { getIssueById },
  } = useIssueDetail();
  const { getStateById } = useProjectState();
  const { getUserDetails } = useMember();
  // the engine moves the state of an acceptance and of its steps: no manual control
  const isStateManaged = useIsSystemManagedWorkItem(workspaceSlug, issueId);
  // derived values
  const issue = getIssueById(issueId);
  if (!issue) return <></>;
  const createdByDetails = getUserDetails(issue?.created_by);
  const projectDetails = getProjectById(issue.project_id);
  const isEstimateEnabled = projectDetails?.estimate;
  const stateDetails = getStateById(issue.state_id);

  return (
    <div>
      <CollapsiblePropertyList
        title={t("common.properties")}
        expandLabel={t("common.expand_properties")}
        collapseLabel={t("common.collapse_properties")}
        headingClassName="text-body-xs-medium"
        listClassName={`mt-3 w-full space-y-3 ${disabled ? "opacity-60" : ""}`}
      >
        <SidebarPropertyListItem propertyKey="state" icon={StateOutline} label={t("common.state")}>
          <div className="w-full" title={isStateManaged ? t("approval.state_managed") : undefined}>
            <StateSelect
              testId="work-item-state-select"
              value={issue?.state_id}
              onChange={(val) => issueOperations.update(workspaceSlug, projectId, issueId, { state_id: val })}
              projectId={projectId}
              issueId={issueId}
              filterAvailableStateIds
              disabled={disabled || isStateManaged}
              variant="select-ghost-md"
              tooltip
            />
          </div>
        </SidebarPropertyListItem>

        <SidebarPropertyListItem propertyKey="assignees" icon={MembersOutline} label={t("common.assignees")}>
          <MemberSelect
            testId="work-item-assignee-select"
            value={issue?.assignee_ids ?? []}
            onChange={(val) => issueOperations.update(workspaceSlug, projectId, issueId, { assignee_ids: val })}
            disabled={disabled}
            projectId={projectId}
            placeholder={t("issue.add.assignee")}
            multiple
            variant="select-ghost-md"
            showLabel={(issue?.assignee_ids?.length ?? 0) <= 1}
            tooltip={{ heading: t("common.assignees") }}
          />
        </SidebarPropertyListItem>

        <SidebarPropertyListItem propertyKey="priority" icon={PriorityOutline} label={t("common.priority")}>
          <PrioritySelect
            testId="work-item-priority-select"
            value={issue?.priority}
            onChange={(val) => issueOperations.update(workspaceSlug, projectId, issueId, { priority: val })}
            disabled={disabled}
            variant="select-ghost-md"
            tooltip
          />
        </SidebarPropertyListItem>

        {createdByDetails && (
          <SidebarPropertyListItem
            propertyKey="created_by"
            icon={UserOutline}
            label={t("common.created_by")}
            childrenClassName="px-2"
          >
            <ButtonAvatars
              showTooltip
              userIds={createdByDetails?.display_name?.includes("-intake") ? null : createdByDetails?.id}
            />
            <span className="grow truncate text-body-xs-medium leading-5 text-secondary">
              {createdByDetails?.display_name?.includes("-intake") ? "Pi-Plane" : createdByDetails?.display_name}
            </span>
          </SidebarPropertyListItem>
        )}

        <WorkItemPlanningDates
          issue={issue}
          projectId={projectId}
          stateGroup={stateDetails?.group}
          disabled={disabled}
          onUpdate={(data) => issueOperations.update(workspaceSlug, projectId, issueId, data)}
        />

        {isEstimateEnabled && (
          <SidebarPropertyListItem propertyKey="estimate" icon={EstimateOutline} label={t("common.estimate")}>
            <EstimateSelect
              value={issue.estimate_point ?? undefined}
              onChange={(val) => issueOperations.update(workspaceSlug, projectId, issueId, { estimate_point: val })}
              projectId={projectId}
              disabled={disabled}
              variant="select-ghost-md"
              placeholder={t("none")}
              tooltip
            />
          </SidebarPropertyListItem>
        )}

        {projectDetails?.module_view && (
          <SidebarPropertyListItem propertyKey="modules" icon={ModuleOutline} label={t("common.modules")}>
            <IssueModuleSelect
              className="w-full grow"
              workspaceSlug={workspaceSlug}
              projectId={projectId}
              issueId={issueId}
              issueOperations={issueOperations}
              disabled={disabled}
            />
          </SidebarPropertyListItem>
        )}

        {projectDetails?.cycle_view && (
          <SidebarPropertyListItem
            propertyKey="cycle"
            icon={CyclesOutline}
            label={t("common.cycle")}
            appendElement={<TransferHopInfo workItem={issue} />}
          >
            <IssueCycleSelect
              className="h-7.5 w-full grow"
              workspaceSlug={workspaceSlug}
              projectId={projectId}
              issueId={issueId}
              issueOperations={issueOperations}
              disabled={disabled}
            />
          </SidebarPropertyListItem>
        )}

        <SidebarPropertyListItem propertyKey="parent" icon={ParentOutline} label={t("common.parent")}>
          <IssueParentSelectRoot
            className="h-7.5 w-full grow"
            disabled={disabled}
            issueId={issueId}
            issueOperations={issueOperations}
            projectId={projectId}
            workspaceSlug={workspaceSlug}
          />
        </SidebarPropertyListItem>

        <SidebarPropertyListItem propertyKey="labels" icon={LabelsOutline} label={t("common.labels")}>
          <IssueLabel workspaceSlug={workspaceSlug} projectId={projectId} issueId={issueId} disabled={disabled} />
        </SidebarPropertyListItem>

        <IssueRaciSection workspaceSlug={workspaceSlug} projectId={projectId} issueId={issueId} />

        <IssueWorklogProperty
          workspaceSlug={workspaceSlug}
          projectId={projectId}
          issueId={issueId}
          disabled={disabled}
        />

        <WorkItemAdditionalSidebarProperties
          workItemId={issue.id}
          workItemTypeId={issue.type_id}
          projectId={projectId}
          workspaceSlug={workspaceSlug}
          isEditable={!disabled}
          isPeekView
        />
      </CollapsiblePropertyList>
    </div>
  );
});
