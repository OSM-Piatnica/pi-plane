/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useForm } from "react-hook-form";
// plane internal packages
import { Button } from "@makeplane/propel/components/button";
import { setToast } from "@plane/blocks/toast";
import { API_BASE_URL } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import type { IFormattedInstanceConfiguration, TInstanceMicrosoftTodoConfigurationKeys } from "@plane/types";
// components
import type { TControllerInputFormField } from "@/components/common/controller-input";
import { ControllerInput } from "@/components/common/controller-input";
import { CopyField } from "@/components/common/copy-field";
// hooks
import { useInstance } from "@/hooks/store";

type Props = {
  config: IFormattedInstanceConfiguration;
};

type MicrosoftTodoFormValues = Record<
  Exclude<TInstanceMicrosoftTodoConfigurationKeys, "IS_MICROSOFT_TODO_ENABLED">,
  string
>;

type TApiError = { error?: string };

const ENTRA_APP_REGISTRATIONS_URL =
  "https://entra.microsoft.com/#view/Microsoft_AAD_RegisteredApps/ApplicationsListBlade";
const FORM_KEYS = [
  "MICROSOFT_TODO_TENANT_ID",
  "MICROSOFT_TODO_CLIENT_ID",
  "MICROSOFT_TODO_CLIENT_SECRET",
] as const satisfies readonly (keyof MicrosoftTodoFormValues)[];

const formValues = (config: IFormattedInstanceConfiguration): MicrosoftTodoFormValues => ({
  MICROSOFT_TODO_TENANT_ID: config.MICROSOFT_TODO_TENANT_ID ?? "",
  MICROSOFT_TODO_CLIENT_ID: config.MICROSOFT_TODO_CLIENT_ID ?? "",
  MICROSOFT_TODO_CLIENT_SECRET: config.MICROSOFT_TODO_CLIENT_SECRET ?? "",
});

export function InstanceMicrosoftTodoConfigForm(props: Props) {
  const { config } = props;
  const { t } = useTranslation();
  // store
  const { updateInstanceConfigurations } = useInstance();
  // form data
  const {
    handleSubmit,
    control,
    reset,
    formState: { errors, isDirty, dirtyFields, isSubmitting },
  } = useForm<MicrosoftTodoFormValues>({ defaultValues: formValues(config) });

  // The address Microsoft sends people back to; it is served by the API of this instance (as on the SSO page)
  const originURL = API_BASE_URL || (typeof window !== "undefined" ? window.location.origin : "");
  const redirectUri = `${originURL}/auth/microsoft-todo/callback/`;

  const fields: TControllerInputFormField<MicrosoftTodoFormValues>[] = [
    {
      key: "MICROSOFT_TODO_TENANT_ID",
      type: "text",
      label: t("microsoft_todo_admin.tenant_id"),
      description: (
        <a
          href={ENTRA_APP_REGISTRATIONS_URL}
          target="_blank"
          className="text-accent-primary hover:underline"
          rel="noreferrer"
        >
          {t("microsoft_todo_admin.tenant_id_description")}
        </a>
      ),
      placeholder: "72f988bf-86f1-41af-91ab-2d7cd011db47",
      error: Boolean(errors.MICROSOFT_TODO_TENANT_ID),
      required: true,
    },
    {
      key: "MICROSOFT_TODO_CLIENT_ID",
      type: "text",
      label: t("microsoft_todo_admin.client_id"),
      description: t("microsoft_todo_admin.client_id_description"),
      placeholder: "6731de76-14a6-49ae-97bc-6eba6914391e",
      error: Boolean(errors.MICROSOFT_TODO_CLIENT_ID),
      required: true,
    },
    {
      key: "MICROSOFT_TODO_CLIENT_SECRET",
      type: "password",
      label: t("microsoft_todo_admin.client_secret"),
      description: t("microsoft_todo_admin.client_secret_description"),
      placeholder: t("microsoft_todo_admin.client_secret_placeholder"),
      error: Boolean(errors.MICROSOFT_TODO_CLIENT_SECRET),
      required: true,
    },
  ];

  const onSubmit = async (formData: MicrosoftTodoFormValues) => {
    const values: MicrosoftTodoFormValues = {
      MICROSOFT_TODO_TENANT_ID: formData.MICROSOFT_TODO_TENANT_ID.trim(),
      MICROSOFT_TODO_CLIENT_ID: formData.MICROSOFT_TODO_CLIENT_ID.trim(),
      MICROSOFT_TODO_CLIENT_SECRET: formData.MICROSOFT_TODO_CLIENT_SECRET.trim(),
    };
    // Only what the administrator changed is sent, as on the SharePoint page
    const payload: Partial<MicrosoftTodoFormValues> = {};
    for (const key of FORM_KEYS) {
      if (dirtyFields[key]) payload[key] = values[key];
    }
    try {
      await updateInstanceConfigurations(payload);
      reset(values);
      setToast({ type: "success", title: t("success"), message: t("microsoft_todo_admin.settings_saved") });
    } catch (error) {
      setToast({
        type: "error",
        title: t("error"),
        message: (error as TApiError)?.error ?? t("microsoft_todo_admin.settings_save_failed"),
      });
    }
  };

  return (
    <div className="space-y-8">
      <div className="space-y-4">
        <div>
          <div className="pb-1 text-18 font-medium text-primary">{t("microsoft_todo_admin.app_registration")}</div>
          <div className="text-13 font-regular text-tertiary">
            {t("microsoft_todo_admin.app_registration_description")}
          </div>
        </div>
        <div className="grid w-full grid-cols-1 items-start gap-x-12 gap-y-8 lg:grid-cols-2">
          {fields.map((field) => (
            <ControllerInput
              key={field.key}
              control={control}
              type={field.type}
              name={field.key}
              label={field.label}
              description={field.description}
              placeholder={field.placeholder}
              error={field.error}
              required={field.required}
            />
          ))}
          <CopyField
            label={t("microsoft_todo_admin.redirect_uri")}
            url={redirectUri}
            description={t("microsoft_todo_admin.redirect_uri_description")}
          />
        </div>
        <div>
          <Button
            variant="primary"
            size="md"
            stretch="auto"
            onClick={handleSubmit(onSubmit)}
            loading={isSubmitting}
            disabled={!isDirty || isSubmitting}
            label={isSubmitting ? t("saving") : t("save_changes")}
          />
        </div>
      </div>
    </div>
  );
}
