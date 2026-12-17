/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useCallback, useRef, useState } from "react";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import type { TIssueType, TProjectIssueType } from "@plane/types";
import {
  findApprovalProjectIssueType,
  getLockedProjectIssueType,
  getSelectableProjectIssueTypes,
} from "@/helpers/issue-type-options";
import { IssueTypeService } from "@/services/issue-type.service";

const issueTypeService = new IssueTypeService();

/** Stands for the approval type until a project has it: choosing it links the type, then the real one is selected. */
export const PENDING_APPROVAL_TYPE_ID = "pending-approval-type";

/** The options with the acceptance added, for a project that has no approval type yet. */
export const withPendingApprovalOption = (options: TProjectIssueType[], name: string): TProjectIssueType[] => [
  ...options,
  {
    id: PENDING_APPROVAL_TYPE_ID,
    issue_type_id: PENDING_APPROVAL_TYPE_ID,
    issue_type_detail: {
      id: PENDING_APPROVAL_TYPE_ID,
      name,
      kind: "approval",
      logo_props: { in_use: "icon" },
    } as TIssueType,
    level: 0,
    is_default: false,
  },
];

type TProps = {
  workspaceSlug: string | undefined;
  projectId: string | null | undefined;
  types: TProjectIssueType[];
  /** Reloads the project's types */
  reload: () => Promise<unknown>;
  /** Receives the id of the approval type once it is linked */
  onLinked: (typeId: string) => void;
};

/**
 * Links the workspace's approval type to a project the first time an acceptance is wanted. `linkAndSelect` is for a
 * person who chose the acceptance; `startAsApprovalOnce` selects the type once per project without a choice (the
 * Approvals app starts a work item this way).
 */
export const useApprovalTypeLink = (props: TProps) => {
  const { workspaceSlug, projectId, types, reload, onLinked } = props;
  const { t } = useTranslation();
  const [isLinking, setIsLinking] = useState(false);
  const startedForProjectRef = useRef<string | null>(null);

  const linkAndSelect = useCallback(async (): Promise<boolean> => {
    if (!workspaceSlug || !projectId) return false;
    setIsLinking(true);
    try {
      const approvalType = await issueTypeService.ensureProjectApprovalType(workspaceSlug, projectId);
      await reload();
      onLinked(approvalType.id);
      return true;
    } catch {
      setToast({ type: "error", title: t("error"), message: t("work_item_types.acceptance_unavailable") });
      return false;
    } finally {
      setIsLinking(false);
    }
  }, [workspaceSlug, projectId, reload, onLinked, t]);

  // Selects the approval type once per project: the one it has, else the one it gets linked
  const startAsApprovalOnce = useCallback(() => {
    if (!projectId || startedForProjectRef.current === projectId) return;
    startedForProjectRef.current = projectId;
    const approvalRow = findApprovalProjectIssueType(types);
    if (approvalRow) onLinked(approvalRow.issue_type_id);
    else void linkAndSelect();
  }, [projectId, types, onLinked, linkAndSelect]);

  return { isLinking, linkAndSelect, startAsApprovalOnce };
};

type TFormOptionsProps = {
  types: TProjectIssueType[];
  isLoading: boolean;
  includeSystemManaged: boolean;
  /** A new work item may be an acceptance */
  allowApproval: boolean;
  /** The name of the acceptance option, for a project that has no approval type yet */
  approvalName: string;
};

/** The types the form offers: a project without an approval type still offers the acceptance. */
export const getFormTypeOptions = (props: TFormOptionsProps): TProjectIssueType[] => {
  const { types, isLoading, includeSystemManaged, allowApproval, approvalName } = props;
  const selectable = getSelectableProjectIssueTypes(types, { includeSystemManaged, includeApproval: allowApproval });
  const offersPending = allowApproval && !isLoading && !findApprovalProjectIssueType(types);
  return offersPending ? withPendingApprovalOption(selectable, approvalName) : selectable;
};

/** The link of a system-managed type a work item already has, which is then shown read-only. None when a new work item may pick any. */
export const getFormLockedType = (
  types: TProjectIssueType[],
  typeId: string | null,
  skip: boolean
): TProjectIssueType | null => (skip ? null : getLockedProjectIssueType(types, typeId));
