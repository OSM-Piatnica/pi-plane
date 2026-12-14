/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useEffect, useState } from "react";
import { observer } from "mobx-react";
import useSWR from "swr";
import { CircleAlert, CircleCheck } from "lucide-react";
// plane imports
import { Button } from "@makeplane/propel/components/button";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { calculateTimeAgo } from "@plane/utils";
// components
import { ProfileSettingsHeading } from "@/components/settings/profile/heading";
// hooks
import { useCalendarLocale } from "@/hooks/use-calendar-locale";
// services
import {
  currentPathForMicrosoftTodo,
  MICROSOFT_TODO_RESULT_PARAM as RESULT_PARAM,
  MicrosoftTodoService,
} from "@/services/microsoft-todo.service";

const microsoftTodoService = new MicrosoftTodoService();
const MICROSOFT_TODO_CONNECTION = "MICROSOFT_TODO_CONNECTION";
// i18n-ignore: product name
const PRODUCT_NAME = "Microsoft To Do";
const RESULTS = ["connected", "denied", "failed", "unavailable"] as const;
type TResult = (typeof RESULTS)[number];

function MicrosoftTodoLogo() {
  return (
    <svg viewBox="0 0 24 24" className="size-9 shrink-0" aria-hidden="true">
      <rect width="24" height="24" rx="5" fill="#2564cf" />
      <path d="M6.5 12.5l3.5 3.5 7.5-8" fill="none" stroke="#fff" strokeWidth="2.4" strokeLinecap="round" />
    </svg>
  );
}

export const ConnectionsProfileSettings = observer(function ConnectionsProfileSettings() {
  const { t } = useTranslation();
  const { dateFnsLocale } = useCalendarLocale();
  const [isDisconnecting, setIsDisconnecting] = useState(false);
  const { data, mutate } = useSWR(MICROSOFT_TODO_CONNECTION, () => microsoftTodoService.fetchConnection());

  // Back from Microsoft: say how it went once, then drop the parameter from the address
  useEffect(() => {
    const url = new URL(window.location.href);
    const result = url.searchParams.get(RESULT_PARAM) as TResult | null;
    if (!result || !RESULTS.includes(result)) return;
    setToast({
      type: result === "connected" ? "success" : "error",
      title: PRODUCT_NAME,
      message: t(`profile.microsoft_todo.result.${result}`),
    });
    url.searchParams.delete(RESULT_PARAM);
    window.history.replaceState(window.history.state, "", url.toString());
  }, [t]);

  const connect = () => {
    // Back to this very page afterwards: the settings page, or any page with the settings window open
    window.location.href = microsoftTodoService.connectURL(currentPathForMicrosoftTodo());
  };

  const disconnect = async () => {
    setIsDisconnecting(true);
    try {
      await microsoftTodoService.disconnect();
      await mutate();
      setToast({ type: "success", title: PRODUCT_NAME, message: t("profile.microsoft_todo.disconnected") });
    } catch {
      setToast({ type: "error", title: PRODUCT_NAME, message: t("profile.microsoft_todo.result.failed") });
    } finally {
      setIsDisconnecting(false);
    }
  };

  const needsSignIn = data?.connected && data.status === "needs_sign_in";

  return (
    <div className="size-full">
      <ProfileSettingsHeading title={t("profile.actions.connections")} />
      <div className="mt-7 flex flex-col gap-4">
        {data?.available && (
          <div className="flex flex-col gap-4 rounded-lg border border-subtle bg-surface-1 p-4 md:flex-row md:items-start">
            <MicrosoftTodoLogo />
            <div className="flex grow flex-col gap-1">
              <p className="text-body-sm-medium text-primary">{PRODUCT_NAME}</p>
              <p className="text-body-xs-regular text-tertiary">{t("profile.microsoft_todo.description")}</p>
              {data.connected && !needsSignIn && (
                <div className="mt-2 flex flex-col gap-1">
                  <p className="flex items-center gap-1.5 text-body-xs-medium text-success-primary">
                    <CircleCheck className="size-3.5" />
                    {t("profile.microsoft_todo.connected_as", { email: data.account_email ?? "" })}
                  </p>
                  <p className="text-body-xs-regular text-tertiary">
                    {data.last_synced_at
                      ? t("profile.microsoft_todo.last_synced", {
                          time: calculateTimeAgo(data.last_synced_at, dateFnsLocale),
                        })
                      : t("profile.microsoft_todo.first_sync")}
                  </p>
                  <p className="text-body-xs-regular text-tertiary">{t("profile.microsoft_todo.disconnect_note")}</p>
                </div>
              )}
              {needsSignIn && (
                <p className="mt-2 flex items-start gap-1.5 text-body-xs-medium text-danger-primary">
                  <CircleAlert className="mt-0.5 size-3.5 shrink-0" />
                  {t("profile.microsoft_todo.needs_sign_in")}
                </p>
              )}
            </div>
            <div className="flex shrink-0 gap-2">
              {!data.connected && (
                <Button
                  variant="primary"
                  size="md"
                  stretch="auto"
                  label={t("profile.microsoft_todo.connect")}
                  onClick={connect}
                />
              )}
              {needsSignIn && (
                <Button
                  variant="primary"
                  size="md"
                  stretch="auto"
                  label={t("profile.microsoft_todo.reconnect")}
                  onClick={connect}
                />
              )}
              {data.connected && (
                <Button
                  variant="secondary"
                  size="md"
                  stretch="auto"
                  label={t("profile.microsoft_todo.disconnect")}
                  onClick={() => void disconnect()}
                  loading={isDisconnecting}
                  disabled={isDisconnecting}
                />
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
});
