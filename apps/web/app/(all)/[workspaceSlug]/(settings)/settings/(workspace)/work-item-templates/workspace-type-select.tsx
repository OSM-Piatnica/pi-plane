/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useMemo } from "react";
import { useController, type Control } from "react-hook-form";
import useSWR from "swr";
import { useTranslation } from "@plane/i18n";
import { Layers } from "lucide-react";
import { Select } from "@plane/blocks/select";
import type { TIssue, TProjectIssueType } from "@plane/types";
import { SwitcherIcon } from "@/components/common/switcher-label";
import { IssueTypeService } from "@/services/issue-type.service";

const issueTypeService = new IssueTypeService();

type TProps = {
  control: Control<Partial<TIssue>>;
  workspaceSlug: string;
};

/**
 * The type of a template for every project. Types belong to the workspace, so the template keeps the id; a project
 * that does not use the type leaves it out when the template is applied (the form then keeps its own type).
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
      (data ?? []).map((type) => ({
        id: type.id,
        issue_type_id: type.id,
        issue_type_detail: type,
        level: type.level ?? 0,
        is_default: false,
      })),
    [data]
  );

  const selectedOption = options.find((row) => row.issue_type_id === (field.value ?? null)) ?? null;
  const selected = selectedOption?.issue_type_detail;
  if (!isLoading && options.length === 0) return null;

  return (
    <div className="min-w-0 sm:max-w-[12rem]">
      <Select<TProjectIssueType>
        getValues={() => options}
        value={selectedOption}
        onChange={(value) => field.onChange(value || null)}
        disabled={isLoading}
        getOptionValue={(row) => row.issue_type_id}
        getOptionLabel={(row) => row.issue_type_detail?.name ?? ""}
        getOptionIcon={(row) => (
          <SwitcherIcon logo_props={row.issue_type_detail?.logo_props} LabelIcon={Layers} size={12} />
        )}
        showSearch={false}
        pinSelected={false}
      >
        <Select.Trigger variant="select-md" className="w-full max-w-full truncate" tabIndex={0}>
          {selected ? (
            <span className="flex items-center gap-1.5 truncate">
              <SwitcherIcon logo_props={selected.logo_props} LabelIcon={Layers} size={12} />
              <span className="truncate">{selected.name}</span>
            </span>
          ) : isLoading ? (
            t("work_item_types.loading")
          ) : (
            t("work_item_types.select_placeholder")
          )}
        </Select.Trigger>
      </Select>
    </div>
  );
}
