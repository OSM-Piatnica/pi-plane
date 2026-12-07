/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import { observer } from "mobx-react";
// plane imports
import { Input, InputGroup } from "@makeplane/propel/components/input";
import { Switch } from "@makeplane/propel/components/switch";
import { Button } from "@makeplane/propel/elements/button";
import { setPromiseToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import type { IProject } from "@plane/types";
import { isValidProcedureUrl } from "@plane/utils";
// components
import { SettingsBoxedControlItem } from "@/components/settings/boxed-control-item";
// hooks
import { useProject } from "@/hooks/store/use-project";
import { revalidateProcedureReferences } from "@/hooks/use-procedure-references";
import { useProjectIssueTypes } from "@/hooks/use-project-issue-types";

type Props = {
  projectId: string;
  workspaceSlug: string;
};

type TProcedureFormProps = Props & {
  project: IProject;
};

/** The version of the procedure and the link to its document, saved together. */
const ProcedureDetailsForm = observer(function ProcedureDetailsForm(props: TProcedureFormProps) {
  const { project, projectId, workspaceSlug } = props;
  const { t } = useTranslation();
  const { updateProject } = useProject();
  // the form starts from the saved values; the parent remounts it (key) when they change elsewhere
  const [version, setVersion] = useState(project.procedure_version ?? "");
  const [url, setUrl] = useState(project.procedure_url ?? "");
  const [isSaving, setIsSaving] = useState(false);
  const isUrlValid = isValidProcedureUrl(url);
  const isChanged =
    version.trim() !== (project.procedure_version ?? "") || url.trim() !== (project.procedure_url ?? "");

  const handleSave = () => {
    if (!isUrlValid) return;
    setIsSaving(true);
    const request = updateProject(workspaceSlug, projectId, {
      procedure_version: version.trim() || null,
      procedure_url: url.trim() || null,
    }).finally(() => setIsSaving(false));
    setPromiseToast(request, {
      loading: t("project_components.features.updating"),
      success: { title: t("toast.success"), message: () => t("procedure_reference.settings.saved") },
      error: { title: t("toast.error"), message: () => t("procedure_reference.settings.save_error") },
    });
  };

  return (
    <div className="flex w-full flex-col gap-3 rounded-lg border border-subtle bg-layer-2 px-4 py-3">
      <div className="grid gap-3 md:grid-cols-[12rem_1fr]">
        <label className="flex flex-col gap-1 text-caption-md-regular text-tertiary">
          {t("procedure_reference.settings.version")}
          <InputGroup size="md">
            <Input
              size="md"
              type="text"
              maxLength={64}
              value={version}
              placeholder={t("procedure_reference.settings.version_placeholder")}
              onChange={(e) => setVersion(e.target.value)}
            />
          </InputGroup>
        </label>
        <label className="flex flex-col gap-1 text-caption-md-regular text-tertiary">
          {t("procedure_reference.settings.url")}
          <InputGroup size="md">
            <Input
              size="md"
              type="url"
              maxLength={2048}
              value={url}
              placeholder="https://"
              aria-invalid={!isUrlValid}
              onChange={(e) => setUrl(e.target.value)}
            />
          </InputGroup>
          {!isUrlValid && <span className="text-danger-primary">{t("procedure_reference.settings.url_invalid")}</span>}
        </label>
      </div>
      <div className="flex justify-end">
        <Button
          variant="primary"
          size="sm"
          stretch="auto"
          onClick={handleSave}
          disabled={!isChanged || !isUrlValid || isSaving}
        >
          {t("save")}
        </Button>
      </div>
    </div>
  );
});

/**
 * Procedure references: the switch, which adds the "Procedure step" and "Form" properties to the project's default
 * work item type, and while it is on the version of the procedure and the link to its document.
 */
export const ProjectSettingsProcedureReferencesControl = observer(function ProjectSettingsProcedureReferencesControl(
  props: Props
) {
  const { projectId, workspaceSlug } = props;
  const { t } = useTranslation();
  const { getProjectById, updateProject } = useProject();
  const { types, isLoading } = useProjectIssueTypes(workspaceSlug, projectId);
  const [isUpdating, setIsUpdating] = useState(false);
  // derived values
  const project = getProjectById(projectId);
  const isEnabled = Boolean(project?.is_procedure_reference_enabled);
  const hasDefaultType = types.some((row) => row.is_default);
  // turning it off is always possible; turning it on needs a default type to put the properties on
  const canToggle = isEnabled || hasDefaultType;

  const handleToggle = () => {
    if (!project) return;
    setIsUpdating(true);
    const request = updateProject(workspaceSlug, projectId, { is_procedure_reference_enabled: !isEnabled })
      .then((result) => {
        revalidateProcedureReferences(workspaceSlug, projectId);
        return result;
      })
      .finally(() => setIsUpdating(false));
    setPromiseToast(request, {
      loading: t("project_components.features.updating"),
      success: { title: t("toast.success"), message: () => t("project_components.features.updated") },
      error: { title: t("toast.error"), message: () => t("project_components.features.update_error") },
    });
  };

  return (
    <>
      <SettingsBoxedControlItem
        title={t("procedure_reference.feature.title")}
        description={
          canToggle || isLoading
            ? t("procedure_reference.feature.description")
            : t("procedure_reference.feature.needs_default_type")
        }
        control={
          <Switch
            size="sm"
            checked={isEnabled}
            onCheckedChange={handleToggle}
            disabled={isLoading || isUpdating || !canToggle}
            aria-label={t("procedure_reference.feature.title")}
          />
        }
      />
      {isEnabled && project && (
        <ProcedureDetailsForm
          key={`${project.procedure_version ?? ""}|${project.procedure_url ?? ""}`}
          project={project}
          projectId={projectId}
          workspaceSlug={workspaceSlug}
        />
      )}
    </>
  );
});
