/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { Controller, useFieldArray, type Control } from "react-hook-form";
import useSWR from "swr";
import { Input } from "@makeplane/propel/components/input";
import { CloseOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { userGroupService } from "@/services/user-group.service";
import type { TWorkItemTemplateFormFields } from "./work-item-template-form.types";

type TProps = {
  control: Control<TWorkItemTemplateFormFields>;
  workspaceSlug: string;
};

const T = "workspace_settings.settings.work_item_templates.form";

const newStepKey = () => `step-${Math.random().toString(36).slice(2, 8)}`;

/**
 * The acceptance a template starts: steps, each approved by a person of a group. The person is chosen when the
 * acceptance is created, because a step has one approver and a group has many people. Steps follow one another.
 */
export const WorkItemTemplateWorkflowFields = observer(function WorkItemTemplateWorkflowFields(props: TProps) {
  const { control, workspaceSlug } = props;
  const { t } = useTranslation();
  const { fields, append, remove } = useFieldArray({ control, name: "workflow", keyName: "fieldId" });
  const { data: groups } = useSWR(`USER_GROUPS_${workspaceSlug}`, () => userGroupService.list(workspaceSlug));

  return (
    <div className="space-y-2">
      <h5 className="text-12 font-medium text-primary">{t(`${T}.workflow_title`)}</h5>
      <p className="text-11 text-tertiary">{t(`${T}.workflow_hint`)}</p>
      {fields.map((field, index) => (
        <div key={field.fieldId} className="flex flex-wrap items-center gap-2" data-testid="template-workflow-step">
          <Controller
            control={control}
            name={`workflow.${index}.name`}
            render={({ field: nameField }) => (
              <div className="min-w-40 flex-1">
                <Input
                  size="md"
                  value={nameField.value}
                  onChange={(event) => nameField.onChange(event.target.value)}
                  placeholder={t(`${T}.workflow_step_name`)}
                  aria-label={t(`${T}.workflow_step_name`)}
                />
              </div>
            )}
          />
          <Controller
            control={control}
            name={`workflow.${index}.approver_group_id`}
            render={({ field: groupField }) => (
              <select
                value={groupField.value}
                onChange={(event) => groupField.onChange(event.target.value)}
                aria-label={t(`${T}.workflow_step_group`)}
                className="h-8 rounded-md border border-subtle bg-surface-1 px-1.5 text-13 text-primary"
              >
                <option value="">{t(`${T}.workflow_step_group`)}</option>
                {(groups ?? []).map((group) => (
                  <option key={group.id} value={group.id}>
                    {group.name}
                  </option>
                ))}
              </select>
            )}
          />
          <Controller
            control={control}
            name={`workflow.${index}.due_offset_days`}
            render={({ field: dueField }) => (
              <div className="w-40">
                <Input
                  size="md"
                  type="number"
                  min={0}
                  value={dueField.value ?? ""}
                  onChange={(event) =>
                    dueField.onChange(
                      event.target.value === "" ? null : Math.max(0, Math.floor(Number(event.target.value)))
                    )
                  }
                  placeholder={t(`${T}.workflow_step_due`)}
                  aria-label={t(`${T}.workflow_step_due`)}
                />
              </div>
            )}
          />
          <button
            type="button"
            aria-label={t(`${T}.workflow_step_remove`)}
            className="text-secondary hover:text-primary"
            onClick={() => remove(index)}
          >
            <CloseOutline className="size-4" aria-hidden="true" />
          </button>
        </div>
      ))}
      <button
        type="button"
        className="text-12 font-medium text-accent-primary"
        onClick={() => append({ key: newStepKey(), name: "", approver_group_id: "", due_offset_days: null })}
      >
        {fields.length === 0 ? t(`${T}.workflow_enable`) : t(`${T}.workflow_add_step`)}
      </button>
    </div>
  );
});
