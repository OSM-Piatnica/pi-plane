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
import type { IFormattedInstanceConfiguration, TInstanceMicrosoftTodoConfigurationKeys } from "@plane/types";
// components
import { CodeBlock } from "@/components/common/code-block";
import type { TControllerInputFormField } from "@/components/common/controller-input";
import { ControllerInput } from "@/components/common/controller-input";
import { CopyField } from "@/components/common/copy-field";
// hooks
import { useInstance } from "@/hooks/store";

// God Mode is in English on every page (as on the SharePoint page), so this copy is not translated.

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
const SAVING_LABEL = "Saving";
const SAVE_LABEL = "Save changes";
const FORM_KEYS = [
  "MICROSOFT_TODO_TENANT_ID",
  "MICROSOFT_TODO_CLIENT_ID",
  "MICROSOFT_TODO_CLIENT_SECRET",
] as const satisfies readonly (keyof MicrosoftTodoFormValues)[];

/** A name as Microsoft Entra shows it (a permission, a page): never translated. */
const code = (name: string) => <CodeBlock darkerShade>{name}</CodeBlock>;

const formValues = (config: IFormattedInstanceConfiguration): MicrosoftTodoFormValues => ({
  MICROSOFT_TODO_TENANT_ID: config.MICROSOFT_TODO_TENANT_ID ?? "",
  MICROSOFT_TODO_CLIENT_ID: config.MICROSOFT_TODO_CLIENT_ID ?? "",
  MICROSOFT_TODO_CLIENT_SECRET: config.MICROSOFT_TODO_CLIENT_SECRET ?? "",
});

export function InstanceMicrosoftTodoConfigForm(props: Props) {
  const { config } = props;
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
      label: "Directory (tenant) ID", // i18n-ignore: God Mode is English-only
      description: (
        <>
          {/* i18n-ignore: God Mode is English-only */}
          Shown on the Overview page of the{" "}
          <a
            href={ENTRA_APP_REGISTRATIONS_URL}
            target="_blank"
            className="text-accent-primary hover:underline"
            rel="noreferrer"
          >
            {/* i18n-ignore: God Mode is English-only */}
            app registration in Microsoft Entra
          </a>
          .
        </>
      ),
      placeholder: "72f988bf-86f1-41af-91ab-2d7cd011db47",
      error: Boolean(errors.MICROSOFT_TODO_TENANT_ID),
      required: true,
    },
    {
      key: "MICROSOFT_TODO_CLIENT_ID",
      type: "text",
      label: "Application (client) ID", // i18n-ignore: God Mode is English-only
      description: (
        <>
          {/* i18n-ignore: God Mode is English-only */}
          Of the app registration that holds the delegated Microsoft Graph permissions {code("Tasks.ReadWrite")},{" "}
          {code("User.Read")}
          {/* i18n-ignore: God Mode is English-only */}
          {" and "}
          {code("offline_access")}
          {/* i18n-ignore: God Mode is English-only */}, with admin consent.
        </>
      ),
      placeholder: "6731de76-14a6-49ae-97bc-6eba6914391e",
      error: Boolean(errors.MICROSOFT_TODO_CLIENT_ID),
      required: true,
    },
    {
      key: "MICROSOFT_TODO_CLIENT_SECRET",
      type: "password",
      label: "Client secret", // i18n-ignore: God Mode is English-only
      description: (
        <>
          {/* i18n-ignore: God Mode is English-only */}
          The value of a secret from {code("Certificates & secrets")}
          {/* i18n-ignore: God Mode is English-only */}, not its ID. It is stored encrypted.
        </>
      ),
      placeholder: "Client secret value", // i18n-ignore: God Mode is English-only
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
      // What was saved is the new starting point: the form is clean again
      reset(values);
      setToast({
        type: "success",
        title: "Success", // i18n-ignore: God Mode is English-only
        message: "Microsoft To Do settings saved", // i18n-ignore: God Mode is English-only
      });
    } catch (error) {
      setToast({
        type: "error",
        title: "Error", // i18n-ignore: God Mode is English-only
        // i18n-ignore: God Mode is English-only
        message: (error as TApiError)?.error ?? "The Microsoft To Do settings could not be saved",
      });
    }
  };

  return (
    <div className="space-y-8">
      <div className="space-y-4">
        <div>
          <div className="pb-1 text-18 font-medium text-primary">
            {/* i18n-ignore: God Mode is English-only */}
            App registration
          </div>
          <div className="text-13 font-regular text-tertiary">
            {/* i18n-ignore: God Mode is English-only */}
            Each person connects their own Microsoft account in the profile settings, under Connections. Pi-Plane then
            reaches only that person&apos;s To Do lists, on their behalf.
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
            label="Redirect URI" // i18n-ignore: God Mode is English-only
            url={redirectUri}
            description={
              <>
                {/* i18n-ignore: God Mode is English-only */}
                Add it to the app registration under {code("Authentication")}
                {/* i18n-ignore: God Mode is English-only */}
                {", as a redirect URI of the "}
                {code("Web")}
                {/* i18n-ignore: God Mode is English-only */}
                {" platform."}
              </>
            }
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
            label={isSubmitting ? SAVING_LABEL : SAVE_LABEL}
          />
        </div>
      </div>
    </div>
  );
}
