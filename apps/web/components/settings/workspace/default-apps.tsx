/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { Select, SelectContent, SelectItem, SelectList, SelectTrigger } from "@makeplane/propel/components/select";
import { setToast } from "@plane/blocks/toast";
import { WORKSPACE_DEFAULT_APP_ROLES } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import type { TAppRailAppKey, TWorkspaceDefaultAppRole } from "@plane/types";
import { getAppRailApp } from "@/components/app-rail/registry";
import { useWorkspaceDefaultApps } from "@/hooks/use-workspace-default-apps";

const NO_DEFAULT = "";

type Props = {
  workspaceSlug: string;
};

/**
 * Workspace settings, Features: the app each workspace role lands in when a person has not chosen
 * their own default app (see `docs/app-rail.md`, "Default app per role"). Workspace admins only; the
 * page already checks that. Renders nothing until the answer has loaded, or when there is only one
 * app to choose from (Projects alone is the same as no default).
 */
export const WorkspaceDefaultApps = observer(function WorkspaceDefaultApps({ workspaceSlug }: Props) {
  const { t } = useTranslation();
  const { data, setRoleDefault } = useWorkspaceDefaultApps(workspaceSlug);

  if (!data?.role_defaults || !data.options) return null;
  const { role_defaults: roleDefaults, options } = data;
  if (WORKSPACE_DEFAULT_APP_ROLES.every((role) => options[role].length <= 1)) return null;

  const appLabel = (key: string) => t(getAppRailApp(key as TAppRailAppKey).i18n_label);

  const handleChange = (role: TWorkspaceDefaultAppRole, value: string | null) => {
    setRoleDefault(role, value || null).catch(() =>
      setToast({ type: "error", title: t("toast.error"), message: t("something_went_wrong_please_try_again") })
    );
  };

  return (
    <div className="mt-8">
      <h3 className="text-body-sm-medium text-primary">{t("workspace_default_apps.title")}</h3>
      <p className="mt-1 text-body-xs-regular text-tertiary">{t("workspace_default_apps.description")}</p>
      <ul className="mt-4 divide-y divide-subtle rounded-md border border-subtle">
        {WORKSPACE_DEFAULT_APP_ROLES.map((role) => {
          const items = [
            { value: NO_DEFAULT, label: t("workspace_default_apps.none") },
            ...options[role].map((key) => ({ value: key, label: appLabel(key) })),
          ];
          return (
            <li key={role} className="flex items-center justify-between gap-4 px-4 py-3">
              <span className="text-body-sm-medium text-primary">{t(`workspace_default_apps.roles.${role}`)}</span>
              <Select<string>
                items={items}
                value={roleDefaults[role] ?? NO_DEFAULT}
                onValueChange={(next) => handleChange(role, next)}
              >
                <SelectTrigger size="md" aria-label={t(`workspace_default_apps.roles.${role}`)} />
                <SelectContent side="bottom" align="end">
                  <SelectList>
                    {items.map((item) => (
                      <SelectItem key={item.value} value={item.value} size="md" label={item.label} />
                    ))}
                  </SelectList>
                </SelectContent>
              </Select>
            </li>
          );
        })}
      </ul>
    </div>
  );
});
