/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import { observer } from "mobx-react";
import useSWR from "swr";
import { ListChecks } from "lucide-react";
// plane internal packages
import { Switch } from "@makeplane/propel/components/switch";
import { setPromiseToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
// components
import { AuthenticationMethodCard } from "@/components/authentication/authentication-method-card";
import { PageWrapper } from "@/components/common/page-wrapper";
import { Skeleton } from "@/components/common/skeleton";
// hooks
import { useInstance } from "@/hooks/store";
// types
import type { Route } from "./+types/page";
// local
import { InstanceMicrosoftTodoConfigForm } from "./form";

const InstanceMicrosoftTodoPage = observer(function InstanceMicrosoftTodoPage(_props: Route.ComponentProps) {
  const { t } = useTranslation();
  // store
  const { fetchInstanceConfigurations, formattedConfig, updateInstanceConfigurations } = useInstance();
  // state
  const [isSubmitting, setIsSubmitting] = useState<boolean>(false);

  useSWR("INSTANCE_CONFIGURATIONS", () => fetchInstanceConfigurations());

  const isEnabled = formattedConfig?.IS_MICROSOFT_TODO_ENABLED === "1";
  const hasCredentials =
    Boolean(formattedConfig?.MICROSOFT_TODO_TENANT_ID) &&
    Boolean(formattedConfig?.MICROSOFT_TODO_CLIENT_ID) &&
    Boolean(formattedConfig?.MICROSOFT_TODO_CLIENT_SECRET);
  // Turning it off always works; turning it on needs the app registration
  const canToggle = Boolean(formattedConfig) && !isSubmitting && (isEnabled || hasCredentials);

  const toggle = async () => {
    const value = isEnabled ? "0" : "1";
    setIsSubmitting(true);
    const updateConfigPromise = updateInstanceConfigurations({ IS_MICROSOFT_TODO_ENABLED: value });

    setPromiseToast(updateConfigPromise, {
      loading: t("microsoft_todo_admin.saving_configuration"),
      success: {
        title: t("microsoft_todo_admin.configuration_saved"),
        message: () => t(value === "1" ? "microsoft_todo_admin.now_enabled" : "microsoft_todo_admin.now_disabled"),
      },
      error: {
        title: t("error"),
        message: () => t("microsoft_todo_admin.configuration_save_failed"),
      },
    });

    try {
      await updateConfigPromise;
    } catch (error) {
      console.error(error);
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <PageWrapper
      customHeader={
        <AuthenticationMethodCard
          name="Microsoft To Do" // i18n-ignore: product name
          description={
            hasCredentials || isEnabled
              ? t("microsoft_todo_admin.page_description")
              : t("microsoft_todo_admin.page_description_setup")
          }
          icon={<ListChecks className="h-5 w-5 text-secondary" aria-hidden="true" />}
          config={
            <Switch
              aria-label={t("microsoft_todo_admin.enable")}
              checked={isEnabled}
              onCheckedChange={() => {
                void toggle();
              }}
              size="sm"
              disabled={!canToggle}
            />
          }
          disabled={!canToggle}
          withBorder={false}
        />
      }
    >
      {formattedConfig ? (
        <InstanceMicrosoftTodoConfigForm config={formattedConfig} />
      ) : (
        <Skeleton className="space-y-8">
          <Skeleton.Item height="50px" width="25%" />
          <Skeleton.Item height="50px" />
          <Skeleton.Item height="50px" />
          <Skeleton.Item height="50px" width="50%" />
        </Skeleton>
      )}
    </PageWrapper>
  );
});

// i18n-ignore: product names in the browser tab title, like the other God Mode pages
export const meta: Route.MetaFunction = () => [{ title: "Microsoft To Do - God Mode" }];

export default InstanceMicrosoftTodoPage;
