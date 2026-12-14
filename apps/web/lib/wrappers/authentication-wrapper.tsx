/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * Modified by Okręgowa Spółdzielnia Mleczarska w Piątnicy in 2026.
 * See the LICENSE file for details.
 */

import { useEffect, type ReactNode } from "react";
import { observer } from "mobx-react";
import { useSearchParams } from "next/navigation";
import useSWR from "swr";
// components
import { LogoSpinner } from "@/components/common/logo-spinner";
// helpers
import { isValidNextPath } from "@plane/utils";
import { EPageTypes } from "@/helpers/authentication.helper";
// hooks
import { useRoutePolicy } from "@/app/compat/next/route-policy-context";
import { useWorkspace } from "@/hooks/store/use-workspace";
import { useUser, useUserProfile, useUserSettings } from "@/hooks/store/user";
import { redirectToPath, redirectToSignIn } from "@/lib/auth-redirect";

type TPageType = EPageTypes;

type TAuthenticationWrapper = {
  children: ReactNode;
  pageType?: TPageType;
};

// Delegates to the shared isValidNextPath (@plane/utils) instead of a local
// reimplementation. A from-scratch version here previously resolved the
// value against location.origin and required the result to stay
// same-origin — which has its own gap: a next_path like "http:evil.com"
// resolves AS IF relative whenever the input's scheme happens to match the
// real origin's own scheme, e.g. any self-hosted deployment actually
// serving over plain http (verified directly: this bypasses the
// location.origin-based check on an http:// origin, though not on https://,
// since the schemes then differ). isValidNextPath closes this by requiring
// a literal leading "/" (and rejecting "//") before any URL-based
// comparison, so it doesn't depend on which scheme the real origin happens
// to use.
const isValidURL = isValidNextPath;

function RedirectSpinner() {
  return (
    <div className="relative flex h-screen w-full items-center justify-center">
      <LogoSpinner />
    </div>
  );
}

function SignInRedirect() {
  useEffect(() => {
    // Load sign-in as a new document so a pending router transition cannot keep the protected route mounted.
    redirectToSignIn(window.location);
  }, []);

  return <RedirectSpinner />;
}

/**
 * Leaves the page once, after render, as a new document. A router.push from render ran again on
 * every re-render of this observer, each one cancelling the previous navigation, so after SSO the
 * sign-in page (`/?next_path=/osm/`) never reached the workspace: blank page, progress bar stuck.
 */
function PathRedirect({ to, nextPath }: { to: string; nextPath?: string | null }) {
  const { defaultWorkspaceSlug } = useRoutePolicy();

  useEffect(() => {
    const location = window.location;
    if (nextPath && isValidURL(nextPath) && redirectToPath(location, nextPath, defaultWorkspaceSlug)) return;

    redirectToPath(location, to, defaultWorkspaceSlug);
  }, [defaultWorkspaceSlug, nextPath, to]);

  return <RedirectSpinner />;
}

export const AuthenticationWrapper = observer(function AuthenticationWrapper(props: TAuthenticationWrapper) {
  const searchParams = useSearchParams();
  const nextPath = searchParams.get("next_path");
  // props
  const { children, pageType = EPageTypes.AUTHENTICATED } = props;
  // hooks
  const { isLoading: isUserLoading, data: currentUser, fetchCurrentUser } = useUser();
  const { data: currentUserProfile } = useUserProfile();
  const { data: currentUserSettings } = useUserSettings();
  const { loader: workspacesLoader, workspaces } = useWorkspace();

  const { isLoading: isUserSWRLoading } = useSWR("USER_INFORMATION", async () => await fetchCurrentUser(), {
    revalidateOnFocus: false,
    shouldRetryOnError: false,
  });

  const isUserOnboard =
    currentUserProfile?.is_onboarded ||
    (currentUserProfile?.onboarding_step?.profile_complete &&
      currentUserProfile?.onboarding_step?.workspace_create &&
      currentUserProfile?.onboarding_step?.workspace_invite &&
      currentUserProfile?.onboarding_step?.workspace_join) ||
    false;

  const getWorkspaceFallbackPath = (): string => {
    const slug =
      currentUserSettings?.workspace?.last_workspace_slug || currentUserSettings?.workspace?.fallback_workspace_slug;
    return slug && Object.values(workspaces || {}).some((workspace) => workspace.slug === slug)
      ? `/${slug}`
      : "/create-workspace";
  };

  if ((isUserSWRLoading || isUserLoading || workspacesLoader) && !currentUser?.id)
    return (
      <div className="relative flex h-screen w-full items-center justify-center">
        <LogoSpinner />
      </div>
    );

  if (pageType === EPageTypes.PUBLIC) return <>{children}</>;

  if (pageType === EPageTypes.NON_AUTHENTICATED) {
    if (!currentUser?.id) return <>{children}</>;
    else {
      if (currentUserProfile?.id && isUserOnboard) {
        return <PathRedirect to={getWorkspaceFallbackPath()} nextPath={nextPath} />;
      } else {
        // A new account still follows next_path: an invite link is a public
        // page, and accepting the invite there is what gives the user a
        // workspace before onboarding. Private pages send them on to /onboarding.
        return <PathRedirect to="/onboarding" nextPath={nextPath} />;
      }
    }
  }

  if (pageType === EPageTypes.ONBOARDING) {
    if (!currentUser?.id) {
      return <SignInRedirect />;
    } else {
      if (currentUser && currentUserProfile?.id && isUserOnboard) {
        return <PathRedirect to={getWorkspaceFallbackPath()} nextPath={nextPath} />;
      } else return <>{children}</>;
    }
  }

  if (pageType === EPageTypes.SET_PASSWORD) {
    if (!currentUser?.id) {
      return <SignInRedirect />;
    } else {
      // a user who already has a password has nothing to set: the store skips the request, so the form would fake a success
      if (!currentUser.is_password_autoset) {
        return (
          <PathRedirect
            to={currentUserProfile?.id && isUserOnboard ? getWorkspaceFallbackPath() : "/onboarding"}
            nextPath={nextPath}
          />
        );
      } else return <>{children}</>;
    }
  }

  if (pageType === EPageTypes.AUTHENTICATED) {
    if (currentUser?.id) {
      if (currentUserProfile && currentUserProfile?.id && isUserOnboard) return <>{children}</>;
      else return <PathRedirect to="/onboarding" />;
    } else {
      return <SignInRedirect />;
    }
  }

  return <>{children}</>;
});
