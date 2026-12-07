/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useMember } from "@/hooks/store/use-member";
import { useProject } from "@/hooks/store/use-project";

export type TFilterOption = { value: string; label: string };

const byLabel = (a: TFilterOption, b: TFilterOption) => a.label.localeCompare(b.label);

/** The people of the workspace as options of a select, by display name */
export const usePersonOptions = (): TFilterOption[] => {
  const {
    workspace: { workspaceMemberIds },
    getUserDetails,
  } = useMember();
  return (workspaceMemberIds ?? [])
    .map((id) => ({ value: id, label: getUserDetails(id)?.display_name ?? "" }))
    .filter((option) => option.label)
    .toSorted(byLabel);
};

/** The projects the person belongs to as options of a select */
export const useProjectOptions = (): TFilterOption[] => {
  const { joinedProjectIds, getPartialProjectById } = useProject();
  return joinedProjectIds
    .map((id) => ({ value: id, label: getPartialProjectById(id)?.name ?? "" }))
    .filter((option) => option.label)
    .toSorted(byLabel);
};
