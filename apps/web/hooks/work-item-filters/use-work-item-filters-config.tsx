/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * Modified by Okręgowa Spółdzielnia Mleczarska w Piątnicy in 2026.
 * See the LICENSE file for details.
 */

import { useCallback, useMemo } from "react";
import { Clock, Hourglass } from "lucide-react";
import {
  AtOutline,
  CalendarOutline,
  CyclesOutline,
  DueDateOutline,
  LabelsOutline,
  NetworkOutline,
  MembersOutline,
  ModuleOutline,
  PriorityOutline,
  ProjectsOutline,
  StartDateOutline,
  StateOutline,
  UserOutline,
} from "@makeplane/propel/icons";
// plane imports
import { Avatar } from "@makeplane/propel/components/avatar";
import { Logo } from "@plane/blocks/emoji-icon-picker";
import { CycleGroupIcon, PriorityIcon, StateGroupIcon } from "@plane/blocks/icons";
import type {
  ICycle,
  IState,
  IUserLite,
  TFilterConfig,
  IIssueLabel,
  IModule,
  IProject,
  TProcedureReferenceKey,
  TWorkItemFilterProperty,
} from "@plane/types";

import {
  getAssigneeFilterConfig,
  getCreatedAtFilterConfig,
  getCreatedByFilterConfig,
  getCriticalPathFilterConfig,
  getExternalWaitFilterConfig,
  getCycleFilterConfig,
  getFileURL,
  getGroupAssigneeFilterConfig,
  getRaciFilterConfig,
  getLabelFilterConfig,
  getMentionFilterConfig,
  getModuleFilterConfig,
  getPriorityFilterConfig,
  getProcedureReferenceFilterConfig,
  getProcedureReferenceValues,
  getProjectFilterConfig,
  getStartDateFilterConfig,
  getStateFilterConfig,
  getStateGroupFilterConfig,
  getSubscriberFilterConfig,
  getTargetDateFilterConfig,
  getUpdatedAtFilterConfig,
  isLoaderReady,
} from "@plane/utils";
// store hooks
import { useCycle } from "@/hooks/store/use-cycle";
import { useLabel } from "@/hooks/store/use-label";
import { useMember } from "@/hooks/store/use-member";
import { useModule } from "@/hooks/store/use-module";
import { useProject } from "@/hooks/store/use-project";
import { useProjectState } from "@/hooks/store/use-project-state";
import { useTranslation } from "@plane/i18n";
import { useFilterableUserGroups } from "@/hooks/use-filterable-user-groups";
import { useDepartments } from "@/hooks/use-departments";
import { useProcedureReferences } from "@/hooks/use-procedure-references";
import { useWorkspaceFeatures } from "@/hooks/use-workspace-features";
import { useFiltersOperatorConfigs } from "@/hooks/rich-filters/use-filters-operator-configs";

export type TWorkItemFiltersEntityProps = {
  workspaceSlug: string;
  cycleIds?: string[];
  labelIds?: string[];
  memberIds?: string[];
  moduleIds?: string[];
  projectId?: string;
  projectIds?: string[];
  stateIds?: string[];
};

export type TUseWorkItemFiltersConfigProps = {
  allowedFilters: TWorkItemFilterProperty[];
} & TWorkItemFiltersEntityProps;

export type TWorkItemFiltersConfig = {
  areAllConfigsInitialized: boolean;
  configs: TFilterConfig<TWorkItemFilterProperty>[];
  configMap: {
    [key in TWorkItemFilterProperty]?: TFilterConfig<TWorkItemFilterProperty>;
  };
  isFilterEnabled: (key: TWorkItemFilterProperty) => boolean;
  members: IUserLite[];
};

/** The RACI filters: departments with any role, then one per role. */
const RACI_FILTER_KEYS: TWorkItemFilterProperty[] = [
  "raci_department_id",
  "raci_responsible_id",
  "raci_approver_id",
  "raci_consulted_id",
  "raci_informed_id",
];

/** The procedure reference filters: the procedure step, then the form. */
const PROCEDURE_REFERENCE_FILTER_KEYS: (TWorkItemFilterProperty & TProcedureReferenceKey)[] = [
  "procedure_ref",
  "form_ref",
];

export const useWorkItemFiltersConfig = (props: TUseWorkItemFiltersConfigProps): TWorkItemFiltersConfig => {
  const { allowedFilters, cycleIds, labelIds, memberIds, moduleIds, projectId, projectIds, stateIds, workspaceSlug } =
    props;
  // store hooks
  const { loader: projectLoader, getProjectById } = useProject();
  const { getCycleById } = useCycle();
  const { getLabelById } = useLabel();
  const { getModuleById } = useModule();
  const { getStateById } = useProjectState();
  const { getUserDetails } = useMember();
  const { groups: filterableGroups } = useFilterableUserGroups(workspaceSlug);
  const { isFeatureEnabled } = useWorkspaceFeatures();
  // derived values
  const { t } = useTranslation();
  const baseOperatorConfigs = useFiltersOperatorConfigs({ workspaceSlug });
  const operatorConfigs = useMemo(() => ({ ...baseOperatorConfigs, t }), [baseOperatorConfigs, t]);
  const filtersToShow = useMemo(() => new Set(allowedFilters), [allowedFilters]);
  const project = useMemo(() => getProjectById(projectId), [projectId, getProjectById]);
  const members: IUserLite[] | undefined = useMemo(
    () =>
      memberIds
        ? (memberIds.map((memberId) => getUserDetails(memberId)).filter((member) => member) as IUserLite[])
        : undefined,
    [memberIds, getUserDetails]
  );
  const workItemStates: IState[] | undefined = useMemo(
    () =>
      stateIds ? (stateIds.map((stateId) => getStateById(stateId)).filter((state) => state) as IState[]) : undefined,
    [stateIds, getStateById]
  );
  const workItemLabels: IIssueLabel[] | undefined = useMemo(
    () =>
      labelIds
        ? (labelIds.map((labelId) => getLabelById(labelId)).filter((label) => label) as IIssueLabel[])
        : undefined,
    [labelIds, getLabelById]
  );
  const cycles = useMemo(
    () => (cycleIds ? (cycleIds.map((cycleId) => getCycleById(cycleId)).filter((cycle) => cycle) as ICycle[]) : []),
    [cycleIds, getCycleById]
  );
  const modules = useMemo(
    () =>
      moduleIds ? (moduleIds.map((moduleId) => getModuleById(moduleId)).filter((module) => module) as IModule[]) : [],
    [moduleIds, getModuleById]
  );
  const projects = useMemo(
    () => (projectIds ? (projectIds.map((id) => getProjectById(id)).filter((p) => p) as IProject[]) : []),
    [projectIds, getProjectById]
  );
  const areAllConfigsInitialized = useMemo(() => isLoaderReady(projectLoader), [projectLoader]);

  /**
   * Checks if a filter is enabled based on the filters to show.
   * @param key - The filter key.
   * @param level - The level of the filter.
   * @returns True if the filter is enabled, false otherwise.
   */
  const isFilterEnabled = useCallback((key: TWorkItemFilterProperty) => filtersToShow.has(key), [filtersToShow]);

  // state group filter config
  const stateGroupFilterConfig = useMemo(
    () =>
      getStateGroupFilterConfig<TWorkItemFilterProperty>("state_group")({
        isEnabled: isFilterEnabled("state_group"),
        filterIcon: StateOutline,
        getOptionIcon: (stateGroupKey) => <StateGroupIcon stateGroup={stateGroupKey} />,
        ...operatorConfigs,
      }),
    [isFilterEnabled, operatorConfigs]
  );

  // state filter config
  const stateFilterConfig = useMemo(
    () =>
      getStateFilterConfig<TWorkItemFilterProperty>("state_id")({
        isEnabled: isFilterEnabled("state_id") && workItemStates !== undefined,
        filterIcon: StateOutline,
        getOptionIcon: (state) => <StateGroupIcon stateGroup={state.group} color={state.color} />,
        states: workItemStates ?? [],
        ...operatorConfigs,
      }),
    [isFilterEnabled, workItemStates, operatorConfigs]
  );

  // label filter config
  const labelFilterConfig = useMemo(
    () =>
      getLabelFilterConfig<TWorkItemFilterProperty>("label_id")({
        isEnabled: isFilterEnabled("label_id") && workItemLabels !== undefined,
        filterIcon: LabelsOutline,
        labels: workItemLabels ?? [],
        getOptionIcon: (color) => (
          <span className="flex size-2.5 flex-shrink-0 rounded-full" style={{ backgroundColor: color }} />
        ),
        ...operatorConfigs,
      }),
    [isFilterEnabled, workItemLabels, operatorConfigs]
  );

  // cycle filter config
  const cycleFilterConfig = useMemo(
    () =>
      getCycleFilterConfig<TWorkItemFilterProperty>("cycle_id")({
        isEnabled: isFilterEnabled("cycle_id") && project?.cycle_view === true && cycles !== undefined,
        filterIcon: CyclesOutline,
        getOptionIcon: (cycleGroup) => <CycleGroupIcon cycleGroup={cycleGroup} className="h-3.5 w-3.5 flex-shrink-0" />,
        cycles: cycles ?? [],
        ...operatorConfigs,
      }),
    [isFilterEnabled, project?.cycle_view, cycles, operatorConfigs]
  );

  // module filter config
  const moduleFilterConfig = useMemo(
    () =>
      getModuleFilterConfig<TWorkItemFilterProperty>("module_id")({
        isEnabled: isFilterEnabled("module_id") && project?.module_view === true && modules !== undefined,
        filterIcon: ModuleOutline,
        getOptionIcon: () => <ModuleOutline className="h-3 w-3 flex-shrink-0" />,
        modules: modules ?? [],
        ...operatorConfigs,
      }),
    [isFilterEnabled, project?.module_view, modules, operatorConfigs]
  );

  // assignee filter config
  const assigneeFilterConfig = useMemo(
    () =>
      getAssigneeFilterConfig<TWorkItemFilterProperty>("assignee_id")({
        isEnabled: isFilterEnabled("assignee_id") && members !== undefined,
        filterIcon: MembersOutline,
        members: members ?? [],
        getOptionIcon: (memberDetails) => (
          <Avatar
            alt={memberDetails.display_name}
            fallback={memberDetails.display_name?.[0]?.toUpperCase()}
            src={getFileURL(memberDetails.avatar_url)}
            size="2xs"
          />
        ),
        ...operatorConfigs,
      }),
    [isFilterEnabled, members, operatorConfigs]
  );

  // group assignee filter config: only when the person may filter by at least one group
  const groupAssigneeFilterConfig = useMemo(
    () =>
      getGroupAssigneeFilterConfig<TWorkItemFilterProperty>("group_assignee_id")({
        isEnabled: isFilterEnabled("group_assignee_id") && (filterableGroups?.length ?? 0) > 0,
        filterIcon: NetworkOutline,
        groups: filterableGroups ?? [],
        ...operatorConfigs,
        // the API does not negate a group filter
        allowNegative: false,
      }),
    [isFilterEnabled, filterableGroups, operatorConfigs]
  );

  // critical path filter config: the schedule analysis is of one project, so only where there is one
  const criticalPathFilterConfig = useMemo(
    () =>
      getCriticalPathFilterConfig<TWorkItemFilterProperty>("is_critical")({
        isEnabled: isFilterEnabled("is_critical") && !!projectId,
        filterIcon: Hourglass,
        ...operatorConfigs,
        // the filter has a "No" of its own
        allowNegative: false,
      }),
    [isFilterEnabled, projectId, operatorConfigs]
  );

  // waiting on external parties (SPEC-03): a plain field of the work item, so in every list
  const externalWaitFilterConfig = useMemo(
    () =>
      getExternalWaitFilterConfig<TWorkItemFilterProperty>("is_external_wait")({
        isEnabled: isFilterEnabled("is_external_wait"),
        filterIcon: Clock,
        ...operatorConfigs,
        // the filter has a "No" of its own
        allowNegative: false,
      }),
    [isFilterEnabled, operatorConfigs]
  );

  // RACI filter configs: where the workspace has RACI on (and, in a project, the project too) and has departments
  const isRaciAvailable =
    isFeatureEnabled("raci") && (projectId ? Boolean(getProjectById(projectId)?.is_raci_enabled) : true);
  const { departments: raciDepartments } = useDepartments(workspaceSlug, isRaciAvailable);
  const raciFilterConfigs = useMemo(
    () =>
      RACI_FILTER_KEYS.map((key) =>
        getRaciFilterConfig<TWorkItemFilterProperty>(key)({
          isEnabled: isRaciAvailable && isFilterEnabled(key) && raciDepartments.length > 0,
          filterIcon: MembersOutline,
          departments: raciDepartments,
          ...operatorConfigs,
          // the API does not negate a RACI filter
          allowNegative: false,
        })
      ),
    [isRaciAvailable, isFilterEnabled, raciDepartments, operatorConfigs]
  );

  // procedure reference filter configs: in a project with the feature on, offering the values its work items have
  const isProcedureReferenceAvailable = Boolean(projectId && project?.is_procedure_reference_enabled);
  const { references: procedureReferences } = useProcedureReferences(
    workspaceSlug,
    projectId,
    isProcedureReferenceAvailable
  );
  const procedureReferenceFilterConfigs = useMemo(
    () =>
      PROCEDURE_REFERENCE_FILTER_KEYS.map((key) => {
        const values = getProcedureReferenceValues(procedureReferences, key);
        return getProcedureReferenceFilterConfig<TWorkItemFilterProperty>(key)({
          isEnabled: isProcedureReferenceAvailable && isFilterEnabled(key) && values.length > 0,
          filterIcon: LabelsOutline,
          values,
          ...operatorConfigs,
          // the API does not negate a procedure reference filter
          allowNegative: false,
        });
      }),
    [isProcedureReferenceAvailable, isFilterEnabled, procedureReferences, operatorConfigs]
  );

  // mention filter config
  const mentionFilterConfig = useMemo(
    () =>
      getMentionFilterConfig<TWorkItemFilterProperty>("mention_id")({
        isEnabled: isFilterEnabled("mention_id") && members !== undefined,
        filterIcon: AtOutline,
        members: members ?? [],
        getOptionIcon: (memberDetails) => (
          <Avatar
            alt={memberDetails.display_name}
            fallback={memberDetails.display_name?.[0]?.toUpperCase()}
            src={getFileURL(memberDetails.avatar_url)}
            size="2xs"
          />
        ),
        ...operatorConfigs,
      }),
    [isFilterEnabled, members, operatorConfigs]
  );

  // created by filter config
  const createdByFilterConfig = useMemo(
    () =>
      getCreatedByFilterConfig<TWorkItemFilterProperty>("created_by_id")({
        isEnabled: isFilterEnabled("created_by_id") && members !== undefined,
        filterIcon: UserOutline,
        members: members ?? [],
        getOptionIcon: (memberDetails) => (
          <Avatar
            alt={memberDetails.display_name}
            fallback={memberDetails.display_name?.[0]?.toUpperCase()}
            src={getFileURL(memberDetails.avatar_url)}
            size="2xs"
          />
        ),
        ...operatorConfigs,
      }),
    [isFilterEnabled, members, operatorConfigs]
  );

  // subscriber filter config
  const subscriberFilterConfig = useMemo(
    () =>
      getSubscriberFilterConfig<TWorkItemFilterProperty>("subscriber_id")({
        isEnabled: isFilterEnabled("subscriber_id") && members !== undefined,
        filterIcon: MembersOutline,
        members: members ?? [],
        getOptionIcon: (memberDetails) => (
          <Avatar
            alt={memberDetails.display_name}
            fallback={memberDetails.display_name?.[0]?.toUpperCase()}
            src={getFileURL(memberDetails.avatar_url)}
            size="2xs"
          />
        ),
        ...operatorConfigs,
      }),
    [isFilterEnabled, members, operatorConfigs]
  );

  // priority filter config
  const priorityFilterConfig = useMemo(
    () =>
      getPriorityFilterConfig<TWorkItemFilterProperty>("priority")({
        isEnabled: isFilterEnabled("priority"),
        filterIcon: PriorityOutline,
        getOptionIcon: (priority) => <PriorityIcon priority={priority} />,
        ...operatorConfigs,
      }),
    [isFilterEnabled, operatorConfigs]
  );

  // start date filter config
  const startDateFilterConfig = useMemo(
    () =>
      getStartDateFilterConfig<TWorkItemFilterProperty>("start_date")({
        isEnabled: true,
        filterIcon: StartDateOutline,
        ...operatorConfigs,
      }),
    [operatorConfigs]
  );

  // finish date filter config (planned / forecast last day of work; independent from the due date)
  const finishDateFilterConfig = useMemo(
    () => ({
      ...getTargetDateFilterConfig<TWorkItemFilterProperty>("finish_date")({
        isEnabled: true,
        filterIcon: DueDateOutline,
        ...operatorConfigs,
      }),
      label: t("common.order_by.finish_date"),
    }),
    [operatorConfigs, t]
  );

  // target date (due date) filter config
  const targetDateFilterConfig = useMemo(
    () =>
      getTargetDateFilterConfig<TWorkItemFilterProperty>("target_date")({
        isEnabled: true,
        filterIcon: DueDateOutline,
        ...operatorConfigs,
      }),
    [operatorConfigs]
  );

  // created at filter config
  const createdAtFilterConfig = useMemo(
    () =>
      getCreatedAtFilterConfig<TWorkItemFilterProperty>("created_at")({
        isEnabled: true,
        filterIcon: CalendarOutline,
        ...operatorConfigs,
      }),
    [operatorConfigs]
  );

  // updated at filter config
  const updatedAtFilterConfig = useMemo(
    () =>
      getUpdatedAtFilterConfig<TWorkItemFilterProperty>("updated_at")({
        isEnabled: true,
        filterIcon: CalendarOutline,
        ...operatorConfigs,
      }),
    [operatorConfigs]
  );

  // project filter config
  const projectFilterConfig = useMemo(
    () =>
      getProjectFilterConfig<TWorkItemFilterProperty>("project_id")({
        isEnabled: isFilterEnabled("project_id") && projects !== undefined,
        filterIcon: ProjectsOutline,
        projects: projects,
        getOptionIcon: (projectOption) => <Logo logo={projectOption.logo_props} size={12} />,
        ...operatorConfigs,
      }),
    [isFilterEnabled, projects, operatorConfigs]
  );

  return {
    areAllConfigsInitialized,
    configs: [
      stateFilterConfig,
      stateGroupFilterConfig,
      assigneeFilterConfig,
      groupAssigneeFilterConfig,
      ...raciFilterConfigs,
      criticalPathFilterConfig,
      ...procedureReferenceFilterConfigs,
      externalWaitFilterConfig,
      priorityFilterConfig,
      projectFilterConfig,
      mentionFilterConfig,
      labelFilterConfig,
      cycleFilterConfig,
      moduleFilterConfig,
      startDateFilterConfig,
      finishDateFilterConfig,
      targetDateFilterConfig,
      createdAtFilterConfig,
      updatedAtFilterConfig,
      createdByFilterConfig,
      subscriberFilterConfig,
    ],
    configMap: {
      project_id: projectFilterConfig,
      state_group: stateGroupFilterConfig,
      state_id: stateFilterConfig,
      label_id: labelFilterConfig,
      cycle_id: cycleFilterConfig,
      module_id: moduleFilterConfig,
      assignee_id: assigneeFilterConfig,
      group_assignee_id: groupAssigneeFilterConfig,
      ...Object.fromEntries(RACI_FILTER_KEYS.map((key, index) => [key, raciFilterConfigs[index]])),
      is_critical: criticalPathFilterConfig,
      ...Object.fromEntries(
        PROCEDURE_REFERENCE_FILTER_KEYS.map((key, index) => [key, procedureReferenceFilterConfigs[index]])
      ),
      is_external_wait: externalWaitFilterConfig,
      mention_id: mentionFilterConfig,
      created_by_id: createdByFilterConfig,
      subscriber_id: subscriberFilterConfig,
      priority: priorityFilterConfig,
      start_date: startDateFilterConfig,
      finish_date: finishDateFilterConfig,
      target_date: targetDateFilterConfig,
      created_at: createdAtFilterConfig,
      updated_at: updatedAtFilterConfig,
    },
    isFilterEnabled,
    members: members ?? [],
  };
};
