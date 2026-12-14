/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * Modified by Okręgowa Spółdzielnia Mleczarska w Piątnicy in 2026.
 * See the LICENSE file for details.
 */

import { useEffect, useMemo, useState } from "react";
import { observer } from "mobx-react";
import { useSearchParams } from "next/navigation";
// icons
import { HideOutline, ShowOutline } from "@makeplane/propel/icons";
// ui
import { Banner } from "@makeplane/propel/components/banner";
import { Input, InputGroup } from "@makeplane/propel/components/input";
import { API_BASE_URL, E_PASSWORD_STRENGTH } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import { Button } from "@makeplane/propel/components/button";
import { PasswordStrengthIndicator } from "@plane/blocks/auth";
// components
import { getPasswordStrength } from "@plane/utils";
// helpers
import type { TAuthErrorInfo } from "@/helpers/authentication.helper";
import { EAuthenticationErrorCodes, EErrorAlertType, authErrorHandler } from "@/helpers/authentication.helper";
// services
import { AuthService } from "@/services/auth.service";
// local imports
import { FormContainer } from "./common/container";
import { AuthFormHeader } from "./common/header";

type TResetPasswordFormValues = {
  email: string;
  password: string;
  confirm_password?: string;
};

const defaultValues: TResetPasswordFormValues = {
  email: "",
  password: "",
};

// services
const authService = new AuthService();

// uidb64 and token go into the form action beside a CSRF token, so only accept the URL-safe characters the API emits
const RESET_LINK_PARAM_REGEX = /^[A-Za-z0-9_-]+$/;

export const ResetPasswordForm = observer(function ResetPasswordForm() {
  // search params
  const searchParams = useSearchParams();
  const uidb64 = searchParams.get("uidb64");
  const token = searchParams.get("token");
  const email = searchParams.get("email");
  const error_code = searchParams.get("error_code");
  const isValidResetLink = RESET_LINK_PARAM_REGEX.test(uidb64 ?? "") && RESET_LINK_PARAM_REGEX.test(token ?? "");
  // states
  const [showPassword, setShowPassword] = useState({
    password: false,
    retypePassword: false,
  });
  const [resetFormData, setResetFormData] = useState<TResetPasswordFormValues>({
    ...defaultValues,
    email: email ? email.toString() : "",
  });
  const [csrfToken, setCsrfToken] = useState<string | undefined>(undefined);
  const [isPasswordInputFocused, setIsPasswordInputFocused] = useState(false);
  const [isRetryPasswordInputFocused, setIsRetryPasswordInputFocused] = useState(false);
  const [errorInfo, setErrorInfo] = useState<TAuthErrorInfo | undefined>(undefined);
  // plane hooks
  const { t } = useTranslation();

  const handleShowPassword = (key: keyof typeof showPassword) =>
    setShowPassword((prev) => ({ ...prev, [key]: !prev[key] }));

  const handleFormChange = (key: keyof TResetPasswordFormValues, value: string) =>
    setResetFormData((prev) => ({ ...prev, [key]: value }));

  useEffect(() => {
    if (isValidResetLink && csrfToken === undefined)
      authService.requestCSRFToken().then((data) => data?.csrf_token && setCsrfToken(data.csrf_token));
  }, [csrfToken, isValidResetLink]);

  const isButtonDisabled = useMemo(
    () =>
      !(
        !!resetFormData.password &&
        getPasswordStrength(resetFormData.password) === E_PASSWORD_STRENGTH.STRENGTH_VALID &&
        resetFormData.password === resetFormData.confirm_password
      ),
    [resetFormData]
  );

  useEffect(() => {
    // an unknown or empty error_code must not hide the invalid-link error
    const errorhandler =
      (error_code ? authErrorHandler(error_code as EAuthenticationErrorCodes, t) : undefined) ??
      (isValidResetLink ? undefined : authErrorHandler(EAuthenticationErrorCodes.INVALID_PASSWORD_TOKEN, t));
    if (errorhandler) setErrorInfo(errorhandler);
  }, [error_code, isValidResetLink, t]);

  const password = resetFormData?.password ?? "";
  const confirmPassword = resetFormData?.confirm_password ?? "";
  const renderPasswordMatchError = !isRetryPasswordInputFocused || confirmPassword.length >= password.length;

  return (
    <FormContainer>
      <AuthFormHeader title={t("core_ui.auth.reset_password")} description={t("core_ui.auth.create_new_password")} />

      {errorInfo && errorInfo?.type === EErrorAlertType.BANNER_ALERT && (
        <Banner
          placement="inline"
          variant="accent"
          role="alert"
          description={errorInfo.message}
          dismissLabel={t("close")}
          onDismiss={() => setErrorInfo(undefined)}
        />
      )}
      {isValidResetLink && (
        <form
          className="space-y-4"
          method="POST"
          action={`${API_BASE_URL}/auth/reset-password/${encodeURIComponent(uidb64 ?? "")}/${encodeURIComponent(token ?? "")}/`}
        >
          <input type="hidden" name="csrfmiddlewaretoken" value={csrfToken} />
          <div className="space-y-1">
            <label className="text-13 font-medium text-tertiary" htmlFor="email">
              {t("auth.common.email.label")}
            </label>
            <InputGroup size="2xl">
              <Input
                size="2xl"
                id="email"
                name="email"
                type="email"
                value={resetFormData.email}
                placeholder={t("auth.common.email.placeholder")}
                autoComplete="off"
                disabled
              />
            </InputGroup>
          </div>
          <div className="space-y-1">
            <label className="text-13 font-medium text-tertiary" htmlFor="password">
              {t("auth.common.password.label")}
            </label>
            <InputGroup size="2xl">
              <Input
                size="2xl"
                type={showPassword.password ? "text" : "password"}
                name="password"
                id="password"
                value={resetFormData.password}
                onChange={(e) => handleFormChange("password", e.target.value)}
                placeholder={t("auth.common.password.placeholder")}
                minLength={8}
                onFocus={() => setIsPasswordInputFocused(true)}
                onBlur={() => setIsPasswordInputFocused(false)}
                autoComplete="new-password"
                // oxlint-disable-next-line jsx-a11y/no-autofocus -- intentional autofocus; behaviour preserved
                autoFocus
              />
              <button
                type="button"
                onClick={() => handleShowPassword("password")}
                className="grid size-5 place-items-center"
              >
                {showPassword.password ? (
                  <HideOutline className="size-5 text-placeholder" />
                ) : (
                  <ShowOutline className="size-5 text-placeholder" />
                )}
              </button>
            </InputGroup>
            <PasswordStrengthIndicator password={resetFormData.password} isFocused={isPasswordInputFocused} />
          </div>
          <div className="space-y-1">
            <label className="text-13 font-medium text-tertiary" htmlFor="confirm_password">
              {t("auth.common.password.confirm_password.label")}
            </label>
            <InputGroup size="2xl">
              <Input
                size="2xl"
                type={showPassword.retypePassword ? "text" : "password"}
                name="confirm_password"
                id="confirm_password"
                value={resetFormData.confirm_password}
                onChange={(e) => handleFormChange("confirm_password", e.target.value)}
                placeholder={t("auth.common.password.confirm_password.placeholder")}
                onFocus={() => setIsRetryPasswordInputFocused(true)}
                onBlur={() => setIsRetryPasswordInputFocused(false)}
                autoComplete="new-password"
              />
              <button
                type="button"
                onClick={() => handleShowPassword("retypePassword")}
                className="grid size-5 place-items-center"
              >
                {showPassword.retypePassword ? (
                  <HideOutline className="size-5 text-placeholder" />
                ) : (
                  <ShowOutline className="size-5 text-placeholder" />
                )}
              </button>
            </InputGroup>
            {!!resetFormData.confirm_password &&
              resetFormData.password !== resetFormData.confirm_password &&
              renderPasswordMatchError && (
                <span className="text-13 text-danger-primary">{t("auth.common.password.errors.match")}</span>
              )}
          </div>
          <Button
            type="submit"
            variant="primary"
            size="lg"
            stretch="full"
            label={t("auth.common.password.submit")}
            disabled={isButtonDisabled}
          />
        </form>
      )}
    </FormContainer>
  );
});
