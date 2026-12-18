/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useMemo } from "react";
import { useController, type Control } from "react-hook-form";
import useSWR from "swr";
import { useTranslation } from "@plane/i18n";
import type { TIssue, TProjectIssueType } from "@plane/types";
import { isSystemManagedType } from "@plane/utils";
import { IssueTypeOptions } from "@/components/issues/issue-modal/issue-type-select";
import { IssueTypeService } from "@/services/issue-type.service";

const issueTypeService = new IssueTypeService();

type TProps = {
  control: Control<Partial<TIssue>>;
  workspaceSlug: string;
};

/**
 * The type of a template for every project. Types belong to the workspace, so the template keeps the id; a project
 * that does not use the type leaves it out when the template is applied (the form then keeps its own type).
 * Acceptance and review are not offered: only the acceptance workflow creates those.
 */
export function WorkspaceTypeSelect(props: TProps) {
  const { control, workspaceSlug } = props;
  const { t } = useTranslation();
  const { field } = useController({ control, name: "type_id" });
  const { data, isLoading } = useSWR(workspaceSlug ? `WORKSPACE_ISSUE_TYPES_ACTIVE_${workspaceSlug}` : null, () =>
    issueTypeService.listWorkspaceTypes(workspaceSlug, true)
  );

  const options = useMemo<TProjectIssueType[]>(
    () =>
      (data ?? [])
        .filter((type) => !isSystemManagedType(type))
        .map((type) => ({
          id: type.id,
          issue_type_id: type.id,
          issue_type_detail: type,
          level: type.level ?? 0,
          is_default: false,
        })),
    [data]
  );

  return (
    <IssueTypeOptions
      options={options}
      value={field.value ?? null}
      onChange={(value) => field.onChange(value)}
      disabled={isLoading}
      label={isLoading ? t("work_item_types.loading") : t("work_item_types.select_placeholder")}
      renderChevron
    />
  );
}
