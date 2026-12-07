/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import { useUser } from "@/hooks/store/user";
import { useAppRailVisibility } from "@/lib/app-rail";
import { dismissRailHint, isRailHintDismissed, shouldShowAppRailHint } from "./rail-hint";
import { useAppRailApps } from "./use-app-rail-apps";

/**
 * State of the first-run hint. Call it from an `observer` component. The hint is kept per person
 * on this device; a blocked storage only hides it until the page is reloaded.
 */
export const useAppRailHint = () => {
  const { data: currentUser } = useUser();
  const { enabledApps } = useAppRailApps();
  const { shouldRenderAppRail } = useAppRailVisibility();
  const [dismissedInSession, setDismissedInSession] = useState<string>();

  const userId = currentUser?.id;
  const isDismissed = Boolean(userId) && (dismissedInSession === userId || isRailHintDismissed(userId!));

  const dismiss = () => {
    if (!userId) return;
    dismissRailHint(userId);
    setDismissedInSession(userId);
  };

  return {
    isVisible: shouldShowAppRailHint({
      userId,
      isRailVisible: shouldRenderAppRail,
      appCount: enabledApps.length,
      isDismissed,
    }),
    enabledApps,
    dismiss,
  };
};
