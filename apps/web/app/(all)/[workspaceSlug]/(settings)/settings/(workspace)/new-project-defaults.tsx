/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { EUserPermissions, EUserPermissionsLevel } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import { setToast } from "@plane/blocks/toast";
import type { TProjectFeatureDefaults } from "@plane/types";
import { useWorkspace } from "@/hooks/store/use-workspace";
import { useUserPermissions } from "@/hooks/store/user";
import { FeatureTogglesEditor } from "./project-templates/feature-toggles-editor";

/** Which features a new project of the workspace starts with. Saved on each switch. */
export const NewProjectDefaults = observer(function NewProjectDefaults() {
  const { t } = useTranslation();
  const { currentWorkspace, updateWorkspace } = useWorkspace();
  const { allowPermissions } = useUserPermissions();
  const isAdmin = allowPermissions([EUserPermissions.ADMIN], EUserPermissionsLevel.WORKSPACE);
  const defaults = currentWorkspace?.project_feature_defaults;

  if (!isAdmin || !currentWorkspace || !defaults) return null;

  const handleChange = async (next: TProjectFeatureDefaults) => {
    try {
      await updateWorkspace(currentWorkspace.slug, { project_feature_defaults: next });
    } catch (error) {
      console.error(error);
      setToast({ type: "error", title: t("toast.error"), message: t("something_went_wrong") });
    }
  };

  return (
    <div className="flex flex-col gap-3 pt-8">
      <div>
        <h4 className="text-body-sm-medium text-primary">
          {t("workspace_settings.settings.general.project_defaults.title")}
        </h4>
        <p className="text-body-xs-regular text-tertiary">
          {t("workspace_settings.settings.general.project_defaults.description")}
        </p>
      </div>
      <FeatureTogglesEditor value={defaults} onChange={handleChange} />
    </div>
  );
});
