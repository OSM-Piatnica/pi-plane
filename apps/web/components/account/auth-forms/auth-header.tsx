/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * Modified by Okręgowa Spółdzielnia Mleczarska w Piątnicy in 2026.
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import useSWR from "swr";
import { validate as uuidValidate } from "uuid";
import { useTranslation } from "@plane/i18n";
import type { IWorkspaceMemberInvitation } from "@plane/types";
import { SLUG_REGEX } from "@plane/utils";
// components
import { LogoSpinner } from "@/components/common/logo-spinner";
import { WorkspaceLogo } from "@/components/workspace/logo";
// helpers
import { EAuthModes, EAuthSteps } from "@/helpers/authentication.helper";
// services
import { WorkspaceService } from "@/services/workspace.service";

type TAuthHeader = {
  workspaceSlug: string | undefined;
  invitationId: string | undefined;
  invitationEmail: string | undefined;
  authMode: EAuthModes;
  currentAuthStep: EAuthSteps;
};

const Titles = {
  [EAuthModes.SIGN_IN]: {
    [EAuthSteps.EMAIL]: {
      header: "app_text.auth_header.work_in_all_dimensions",
      subHeader: "app_text.auth_header.welcome_back",
    },
    [EAuthSteps.PASSWORD]: {
      header: "app_text.auth_header.work_in_all_dimensions",
      subHeader: "app_text.auth_header.welcome_back",
    },
    [EAuthSteps.ONE_TIME_CODE]: {
      header: "app_text.auth_header.work_in_all_dimensions",
      subHeader: "app_text.auth_header.welcome_back",
    },
  },
  [EAuthModes.SIGN_UP]: {
    [EAuthSteps.EMAIL]: {
      header: "app_text.auth_header.work_in_all_dimensions",
      subHeader: "app_text.auth_header.create_your_account",
    },
    [EAuthSteps.PASSWORD]: {
      header: "app_text.auth_header.work_in_all_dimensions",
      subHeader: "app_text.auth_header.create_your_account",
    },
    [EAuthSteps.ONE_TIME_CODE]: {
      header: "app_text.auth_header.work_in_all_dimensions",
      subHeader: "app_text.auth_header.create_your_account",
    },
  },
};

const workSpaceService = new WorkspaceService();

// react-doctor-disable-next-line only-export-components -- observer() wraps a component; the rule does not recognise the MobX HOC, so this export is a component
export const AuthHeader = observer(function AuthHeader(props: TAuthHeader) {
  const { workspaceSlug, invitationId, invitationEmail, authMode, currentAuthStep } = props;
  // plane imports
  const { t } = useTranslation();

  // Both go into an API request path, so accept only a workspace slug and a UUID.
  const isValidInvitation =
    !!workspaceSlug && SLUG_REGEX.test(workspaceSlug) && !!invitationId && uuidValidate(invitationId);
  const { data: invitation, isLoading } = useSWR(
    isValidInvitation ? `WORKSPACE_INVITATION_${workspaceSlug}_${invitationId}` : null,
    async () => workspaceSlug && invitationId && workSpaceService.getWorkspaceInvitation(workspaceSlug, invitationId),
    {
      revalidateOnFocus: false,
      shouldRetryOnError: false,
    }
  );

  const getHeaderSubHeader = (
    step: EAuthSteps,
    mode: EAuthModes,
    workspaceInvitation: IWorkspaceMemberInvitation | undefined,
    email: string | undefined
  ) => {
    if (workspaceInvitation && email && workspaceInvitation.email === email && workspaceInvitation.workspace) {
      const workspace = workspaceInvitation.workspace;
      return {
        header: (
          <div className="relative inline-flex items-center gap-2">
            {t("common.join")}{" "}
            <WorkspaceLogo logo={workspace?.logo_url} name={workspace?.name} classNames="size-9 flex-shrink-0" />{" "}
            {workspace.name}
          </div>
        ),
        subHeader: mode == EAuthModes.SIGN_UP ? t("auth.sign_up.header.label") : t("auth.sign_in.header.label"),
      };
    }

    const title = Titles[mode][step];
    return { header: t(title.header), subHeader: t(title.subHeader) };
  };

  const { header, subHeader } = getHeaderSubHeader(currentAuthStep, authMode, invitation || undefined, invitationEmail);

  if (isLoading)
    return (
      <div className="flex h-full w-full items-center justify-center">
        <LogoSpinner />
      </div>
    );

  return <AuthHeaderBase subHeader={subHeader} header={header} />;
});

type TAuthHeaderBase = {
  header: React.ReactNode;
  subHeader: string;
};

export function AuthHeaderBase(props: TAuthHeaderBase) {
  return (
    <div className="flex flex-col gap-1">
      <span className="text-h4-semibold text-primary">{props.header}</span>
      <span className="text-h4-semibold text-placeholder">{props.subHeader}</span>
    </div>
  );
}
