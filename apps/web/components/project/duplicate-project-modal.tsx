/**
 * Copyright (c) 2026-present Maciej Szymczak and contributors
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * Adapted from the project duplication of Hangar (szymczag/hangar, AGPL-3.0-only).
 * See the LICENSE file for details.
 */

import { useEffect } from "react";
import { useParams } from "next/navigation";
import { Controller, useForm } from "react-hook-form";
import useSWR from "swr";
import { CopyPlus } from "lucide-react";
// plane imports
import {
  PROJECT_COPY_MAX_WORK_ITEMS,
  PROJECT_COPY_WORK_ITEM_PROPERTY_GROUPS,
  PROJECT_IDENTIFIER_MAX_LENGTH,
} from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import { Button } from "@makeplane/propel/components/button";
import { Checkbox } from "@makeplane/propel/components/checkbox";
import {
  Dialog,
  DialogActions,
  DialogBody,
  DialogContent,
  DialogHeader,
  DialogHeading,
  DialogMain,
  DialogTitle,
} from "@makeplane/propel/components/dialog";
import { Field } from "@makeplane/propel/components/field";
import { Input, InputGroup } from "@makeplane/propel/components/input";
import { setToast } from "@plane/blocks/toast";
import type { IProject } from "@plane/types";
import { projectIdentifierSanitizer } from "@plane/utils";
// components
import { GroupedOptionPicker } from "@/components/common/grouped-option-picker";
import type { TOptionGroup } from "@/helpers/option-groups";
// hooks
import { useProject } from "@/hooks/store/use-project";
import { useAppRouter } from "@/hooks/use-app-router";
// services
import { projectGroupService } from "@/services/project/project-group.service";

type TDuplicateProjectModalProps = {
  isOpen: boolean;
  // Only what the form seeds from, so a partial project works here as well as the full record.
  project: Pick<IProject, "id" | "name" | "identifier">;
  onClose: () => void;
};

type TFormValues = {
  name: string;
  identifier: string;
  labels: boolean;
  estimates: boolean;
  intake: boolean;
  members: boolean;
  groups: boolean;
  cycles: boolean;
  modules: boolean;
  views: boolean;
  work_items: boolean;
  workItemProperties: string[];
};

/**
 * Options the API also defaults on. Anything that grants access or carries
 * someone else's work stays off until it is asked for.
 */
const OPTIONAL_COPY_FIELDS = [
  { key: "labels", labelKey: "labels" },
  { key: "estimates", labelKey: "common.estimates" },
  { key: "intake", labelKey: "intake" },
  { key: "members", labelKey: "members" },
  { key: "cycles", labelKey: "cycles" },
  { key: "modules", labelKey: "modules" },
  { key: "views", labelKey: "views" },
  { key: "work_items", labelKey: "work_items" },
] as const;

type TPropertyGroupKey = keyof typeof PROJECT_COPY_WORK_ITEM_PROPERTY_GROUPS;
const PROPERTY_GROUP_KEYS = Object.keys(PROJECT_COPY_WORK_ITEM_PROPERTY_GROUPS) as TPropertyGroupKey[];
// A constant, so the effect that seeds the form does not run again (and undo the person's choices) on every render
const ALL_PROPERTIES: string[] = PROPERTY_GROUP_KEYS.flatMap((groupKey) => [
  ...PROJECT_COPY_WORK_ITEM_PROPERTY_GROUPS[groupKey],
]);

export function DuplicateProjectModal(props: TDuplicateProjectModalProps) {
  const { isOpen, project, onClose } = props;
  // store hooks
  const { duplicateProject } = useProject();
  // router
  const router = useAppRouter();
  const { workspaceSlug } = useParams();
  // translation
  const { t } = useTranslation();
  // form info
  const {
    control,
    formState: { errors, isSubmitting },
    handleSubmit,
    reset,
    setError,
    watch,
  } = useForm<TFormValues>();

  // the option is only offered when there is something to copy
  const { data: sourceGroups } = useSWR(
    isOpen && workspaceSlug ? `PROJECT_GROUPS_${workspaceSlug.toString()}_${project.id}` : null,
    () => projectGroupService.list(workspaceSlug!.toString(), project.id)
  );
  const hasGroups = (sourceGroups?.length ?? 0) > 0;

  // what the work items can carry, as the picker lists it
  const propertyGroups: TOptionGroup[] = PROPERTY_GROUP_KEYS.map((groupKey) => ({
    key: groupKey,
    label: t(`project_components.duplicate_modal.property_groups.${groupKey}`),
    options: PROJECT_COPY_WORK_ITEM_PROPERTY_GROUPS[groupKey].map((property) => ({
      key: property,
      label: t(`project_components.duplicate_modal.properties.${property}`),
    })),
  }));

  // Seed from the source every time the modal opens, so reopening it after a
  // failed submit does not keep a stale name the API already rejected.
  useEffect(() => {
    if (!isOpen) return;
    reset({
      name: `${project.name} (Copy)`,
      // empty: the API derives a free one, whereas the source's own identifier is always taken
      identifier: "",
      labels: true,
      estimates: true,
      intake: true,
      members: false,
      groups: false,
      cycles: false,
      modules: false,
      views: false,
      work_items: false,
      workItemProperties: ALL_PROPERTIES,
    });
  }, [isOpen, project.name, project.identifier, reset]);

  const onSubmit = async (values: TFormValues) => {
    if (!workspaceSlug) return;

    const selected = new Set(values.workItemProperties);
    const chosenProperties = ALL_PROPERTIES.filter((property) => selected.has(property));

    try {
      const copy = await duplicateProject(workspaceSlug.toString(), project.id, {
        name: values.name.trim(),
        ...(values.identifier.trim() ? { identifier: values.identifier.trim().toUpperCase() } : {}),
        include: {
          labels: values.labels,
          estimates: values.estimates,
          intake: values.intake,
          members: values.members,
          // only a project that has groups shows the option
          ...(hasGroups ? { groups: values.groups } : {}),
          cycles: values.cycles,
          modules: values.modules,
          views: values.views,
          work_items: values.work_items,
        },
        // everything switched on is sent as no choice, so a property added later is carried too
        ...(values.work_items && chosenProperties.length < ALL_PROPERTIES.length
          ? { work_item_properties: chosenProperties }
          : {}),
      });

      onClose();
      setToast({
        type: "success",
        title: t("toast.success"),
        message: t("project_components.duplicate_modal.success"),
      });
      router.push(`/${workspaceSlug}/projects/${copy.id}/issues`);
    } catch (error) {
      // The endpoint answers in two shapes: the copy service raises `{ error: CODE }`, while a
      // serializer rejection is DRF's field map, `{ name: [CODE] }`.
      const body = (error as { data?: Record<string, unknown> })?.data ?? {};
      const fieldCodes = (field: string): string[] => {
        const value = body[field];
        return Array.isArray(value) ? value.filter((entry): entry is string => typeof entry === "string") : [];
      };
      const code = typeof body.error === "string" ? body.error : undefined;
      const has = (field: string, wanted: string) => code === wanted || fieldCodes(field).includes(wanted);

      if (has("name", "PROJECT_NAME_ALREADY_EXIST")) {
        setError("name", { message: t("project_name_already_taken") });
        return;
      }
      if (has("identifier", "PROJECT_IDENTIFIER_ALREADY_EXIST")) {
        setError("identifier", { message: t("project_identifier_already_taken") });
        return;
      }
      if (has("name", "PROJECT_NAME_CANNOT_CONTAIN_SPECIAL_CHARACTERS")) {
        setError("name", { message: t("project_name_cannot_contain_special_characters") });
        return;
      }
      const messages: Record<string, string> = {
        PROJECT_TOO_LARGE_TO_COPY_SYNCHRONOUSLY: t("project_components.duplicate_modal.too_large"),
        PROJECT_COPY_ALREADY_RUNNING: t("project_components.duplicate_modal.already_running"),
        PROJECT_TOO_LARGE_TO_COPY: t("project_components.duplicate_modal.work_items_too_large", {
          count: PROJECT_COPY_MAX_WORK_ITEMS,
        }),
      };
      setToast({
        type: "error",
        title: t("toast.error"),
        message: (code && messages[code]) || t("project_components.duplicate_modal.error"),
      });
    }
  };

  return (
    <Dialog
      open={isOpen}
      onOpenChange={(open) => {
        if (!open) onClose();
      }}
    >
      <DialogContent size="lg">
        <form onSubmit={handleSubmit(onSubmit)} className="flex min-h-0 flex-1 flex-col">
          <DialogMain>
            <DialogHeader>
              <div className="flex w-full items-center justify-start gap-6">
                <span className="place-items-center rounded-full bg-layer-1 p-4">
                  <CopyPlus className="h-6 w-6 text-secondary" aria-hidden="true" />
                </span>
                <DialogHeading>
                  <DialogTitle>{t("project_components.duplicate_modal.title")}</DialogTitle>
                </DialogHeading>
              </div>
            </DialogHeader>
            <DialogBody>
              <div className="flex flex-col gap-6">
                <p className="text-13 leading-6 text-secondary">
                  {t("project_components.duplicate_modal.description")}
                </p>

                <div className="flex gap-4">
                  <div className="flex-grow">
                    <label htmlFor="duplicate-project-name" className="text-13 text-secondary">
                      {t("project_name")}
                    </label>
                    <Controller
                      control={control}
                      name="name"
                      rules={{ required: true, maxLength: 255 }}
                      render={({ field: { value, onChange, ref } }) => (
                        <Field name="name" invalid={Boolean(errors.name)}>
                          <InputGroup size="2xl">
                            <Input
                              size="2xl"
                              id="duplicate-project-name"
                              name="name"
                              type="text"
                              value={value ?? ""}
                              onChange={onChange}
                              ref={ref}
                              autoComplete="off"
                            />
                          </InputGroup>
                        </Field>
                      )}
                    />
                    {errors.name?.message && <p className="mt-1 text-11 text-danger-primary">{errors.name.message}</p>}
                  </div>

                  <div className="w-48 flex-shrink-0">
                    <label htmlFor="duplicate-project-identifier" className="text-13 text-secondary">
                      {t("project_id")}
                    </label>
                    <Controller
                      control={control}
                      name="identifier"
                      rules={{ maxLength: PROJECT_IDENTIFIER_MAX_LENGTH }}
                      render={({ field: { value, onChange, ref } }) => (
                        <Field name="identifier" invalid={Boolean(errors.identifier)}>
                          <InputGroup size="2xl">
                            <Input
                              size="2xl"
                              id="duplicate-project-identifier"
                              name="identifier"
                              type="text"
                              value={value ?? ""}
                              // Mirrors the create form: uppercase, no separators, capped.
                              onChange={(event) =>
                                onChange(
                                  projectIdentifierSanitizer(event.target.value.toUpperCase()).slice(
                                    0,
                                    PROJECT_IDENTIFIER_MAX_LENGTH
                                  )
                                )
                              }
                              ref={ref}
                              placeholder={t("project_components.duplicate_modal.identifier_placeholder")}
                              autoComplete="off"
                            />
                          </InputGroup>
                        </Field>
                      )}
                    />
                    {errors.identifier?.message && (
                      <p className="mt-1 text-11 text-danger-primary">{errors.identifier.message}</p>
                    )}
                  </div>
                </div>

                <div>
                  <p className="text-13 font-medium text-primary">
                    {t("project_components.duplicate_modal.what_to_copy")}
                  </p>
                  <p className="mt-1 text-11 text-secondary">{t("project_components.duplicate_modal.always_copied")}</p>
                  <div className="mt-3 grid grid-cols-2 gap-y-2.5">
                    {OPTIONAL_COPY_FIELDS.map((option) => (
                      <Controller
                        key={option.key}
                        control={control}
                        name={option.key}
                        render={({ field: { value, onChange } }) => (
                          <label className="flex cursor-pointer items-center gap-2 text-13 text-secondary">
                            <Checkbox
                              checked={Boolean(value)}
                              onCheckedChange={(checked) => onChange(checked === true)}
                            />
                            <span>{t(option.labelKey)}</span>
                          </label>
                        )}
                      />
                    ))}
                    {hasGroups && (
                      <div className="col-span-2 flex flex-col gap-0.5">
                        <Controller
                          control={control}
                          name="groups"
                          render={({ field: { value, onChange } }) => (
                            <label className="flex cursor-pointer items-center gap-2 text-13 text-secondary">
                              <Checkbox
                                checked={Boolean(value)}
                                onCheckedChange={(checked) => onChange(checked === true)}
                              />
                              <span>{t("project_components.duplicate_modal.groups")}</span>
                            </label>
                          )}
                        />
                        <p className="pl-6 text-11 text-tertiary">
                          {t("project_components.duplicate_modal.groups_hint")}
                        </p>
                      </div>
                    )}
                  </div>
                </div>

                {watch("work_items") && (
                  <div className="flex flex-col gap-3 rounded-lg border border-subtle p-4">
                    <div className="flex flex-col gap-1">
                      <h4 className="text-13 font-medium text-primary">
                        {t("project_components.duplicate_modal.properties_heading")}
                      </h4>
                      <p className="text-11 text-secondary">
                        {t("project_components.duplicate_modal.properties_description")}
                      </p>
                    </div>
                    <Controller
                      control={control}
                      name="workItemProperties"
                      render={({ field: { value, onChange } }) => (
                        <GroupedOptionPicker
                          groups={propertyGroups}
                          value={value}
                          onChange={onChange}
                          idPrefix="duplicate-work-item-property"
                          selectAllLabel={t("project_components.duplicate_modal.select_all")}
                          clearAllLabel={t("project_components.duplicate_modal.clear_all")}
                        />
                      )}
                    />
                    <p className="text-11 text-tertiary">{t("project_components.duplicate_modal.properties_note")}</p>
                  </div>
                )}
              </div>
            </DialogBody>
          </DialogMain>
          <DialogActions>
            <Button variant="secondary" size="md" stretch="auto" label={t("cancel")} onClick={onClose} />
            <Button
              variant="primary"
              size="md"
              stretch="auto"
              type="submit"
              label={
                isSubmitting
                  ? t("project_components.duplicate_modal.submitting")
                  : t("project_components.duplicate_modal.submit")
              }
              loading={isSubmitting}
            />
          </DialogActions>
        </form>
      </DialogContent>
    </Dialog>
  );
}
