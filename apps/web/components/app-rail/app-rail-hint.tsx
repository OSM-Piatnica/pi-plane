/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { Button } from "@makeplane/propel/components/button";
import { useTranslation } from "@plane/i18n";
import { useAppRailHint } from "./use-app-rail-hint";

/**
 * A small first-run note that says what the rail is and which apps the person has. It sits beside
 * the page and never covers it (`pointer-events` only on the card), is announced politely and is
 * closed with a button. See "First-run hint" in `docs/app-rail.md`.
 */
export const AppRailHint = observer(function AppRailHint() {
  const { t } = useTranslation();
  const { isVisible, enabledApps, dismiss } = useAppRailHint();

  if (!isVisible) return null;
  const apps = enabledApps.map((app) => t(app.i18n_label)).join(", ");

  return (
    <div
      role="status"
      aria-live="polite"
      className="pointer-events-none fixed bottom-4 left-4 z-30 flex max-w-xs md:left-20"
    >
      <div className="pointer-events-auto flex flex-col gap-2 rounded-lg border border-subtle bg-surface-1 p-3 shadow-raised-200">
        <p className="text-13 font-semibold text-primary">{t("app_rail.hint.title")}</p>
        <p className="text-13 text-secondary">{t("app_rail.hint.description", { apps })}</p>
        <div>
          <Button variant="secondary" size="sm" stretch="auto" label={t("app_rail.hint.dismiss")} onClick={dismiss} />
        </div>
      </div>
    </div>
  );
});
