/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import useSWR from "swr";
import { EUserPermissions, EUserPermissionsLevel } from "@plane/constants";
import {
  buildVersionRows,
  draftFromSteps,
  getAcceptanceControls,
  getApprovedStepCount,
  getMyAvailableSteps,
  getPanelStepRows,
  getRemarkTarget,
} from "@plane/utils";
import { openRemarkCount } from "@/components/document-annotations";
import { useAcceptance } from "@/components/acceptance/use-acceptance";
import { useAcceptanceActions } from "@/components/acceptance/use-acceptance-actions";
import { useAcceptanceVersions, useVersionSource } from "@/components/acceptance/use-acceptance-versions";
import { useDocumentAnnotation } from "@/hooks/store/use-document-annotation";
import { useIssueDetail } from "@/hooks/store/use-issue-detail";
import { useMember } from "@/hooks/store/use-member";
import { useProject } from "@/hooks/store/use-project";
import { useProjectState } from "@/hooks/store/use-project-state";
import { useUserPermissions } from "@/hooks/store/user";

/**
 * The work item of the acceptance, and the project data the workflow editor and the permissions read (members, states,
 * the person's role), loaded once for the page.
 */
const useAcceptanceWorkItem = (workspaceSlug: string, projectId: string, issueId: string) => {
  const {
    issue: { getIssueById },
    fetchIssue,
  } = useIssueDetail();
  const { fetchProjectDetails, getProjectById } = useProject();
  const { fetchUserProjectInfo } = useUserPermissions();
  const { fetchProjectStates } = useProjectState();
  const {
    project: { fetchProjectMembers },
  } = useMember();
  useSWR(
    `APPROVALS_WORK_ITEM_${workspaceSlug}_${projectId}_${issueId}`,
    async () => {
      await fetchIssue(workspaceSlug, projectId, issueId);
      await Promise.all([
        fetchProjectDetails(workspaceSlug, projectId),
        fetchUserProjectInfo(workspaceSlug, projectId),
        fetchProjectMembers(workspaceSlug, projectId),
        fetchProjectStates(workspaceSlug, projectId),
      ]).catch(() => undefined);
    },
    { revalidateOnFocus: false }
  );
  const issue = getIssueById(issueId);
  const project = getProjectById(projectId);
  return { issue, projectIdentifier: project?.identifier };
};

/**
 * Everything the full-screen Layout / Artwork page shows and does: the acceptance, the version on the screen and its
 * file, the steps, the actions (approve, request corrections, add a version, configure the workflow) and the state
 * of the dialogs. The same hooks as the panel on the work item (C4), so both behave alike.
 */
export const useApprovalScreen = (workspaceSlug: string, projectId: string, issueId: string) => {
  const annotations = useDocumentAnnotation();
  const { allowPermissions } = useUserPermissions();
  const workItem = useAcceptanceWorkItem(workspaceSlug, projectId, issueId);
  const { approval, isLoading, error, refresh } = useAcceptance(workspaceSlug, projectId, issueId, true);
  const [isEditing, setIsEditing] = useState(false);
  const [isChoosing, setIsChoosing] = useState(false);
  const [isRequesting, setIsRequesting] = useState(false);
  const [delegatingStepId, setDelegatingStepId] = useState<string | undefined>(undefined);
  const versions = useAcceptanceVersions(workspaceSlug, projectId, issueId, approval);
  const actions = useAcceptanceActions({
    workspaceSlug,
    projectId,
    issueId,
    currentVersion: approval?.current_version,
    refresh,
    onApproved: () => setIsChoosing(false),
    onVersionAdded: () => versions.setViewedNumber(undefined),
    onVersionWithdrawn: () => versions.setViewedNumber(undefined),
    onFileRemoved: () => versions.setViewedNumber(undefined),
  });
  const sourceOf = useVersionSource(workspaceSlug, projectId, versions.documentDetail);

  const canUpload = allowPermissions(
    [EUserPermissions.ADMIN, EUserPermissions.MEMBER],
    EUserPermissionsLevel.PROJECT,
    workspaceSlug,
    projectId
  );
  const myAvailable = approval ? getMyAvailableSteps(approval) : [];
  const controls = approval
    ? getAcceptanceControls({ approval, disabled: false, canUpload, availableStepCount: myAvailable.length })
    : undefined;
  const versionRows = buildVersionRows(versions.versions ?? [], approval ? getApprovedStepCount(approval) : 0);
  const shownRow = versionRows.find((row) => row.number === versions.shownNumber);
  const stepRows = approval ? getPanelStepRows(approval, versions.isViewingOlder, versions.olderDetail) : [];

  // the open remarks of the version count as the reason (decision 2): know them before asking
  const remarkTarget = approval ? getRemarkTarget(approval) : undefined;
  const startRequestingCorrections = () => {
    if (remarkTarget) {
      void annotations.fetchAnnotations({ workspaceSlug, projectId, ...remarkTarget, isLatest: true });
    }
    setIsRequesting(true);
  };
  const countOpenRemarks = () => {
    if (!remarkTarget) return 0;
    const list = annotations.getAnnotations(remarkTarget);
    return list ? openRemarkCount(list) : 0;
  };

  return {
    ...workItem,
    approval,
    isLoading,
    error,
    refresh,
    controls,
    versions,
    versionRows,
    shownRow,
    stepRows,
    sourceOf,
    myAvailable,
    initialDraft: approval ? draftFromSteps(approval.steps) : [],
    actions,
    dialogs: {
      isEditing,
      isChoosing,
      isRequesting,
      delegatingStepId,
      setIsEditing,
      setIsChoosing,
      setIsRequesting,
      setDelegatingStepId,
    },
    startRequestingCorrections,
    countOpenRemarks,
  };
};
