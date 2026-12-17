/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * Modified by Okręgowa Spółdzielnia Mleczarska w Piątnicy in 2026.
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
// plane imports
import { useTranslation } from "@plane/i18n";
// ui
import { Button } from "@makeplane/propel/components/button";
import { Tooltip } from "@makeplane/propel/components/tooltip";
// hooks
import { useInstanceVersionLabel } from "@/hooks/use-instance-version";
import { usePlatformOS } from "@/hooks/use-platform-os";

const PI_PLANE_REPO_URL = "https://github.com/OSM-Piatnica/pi-plane";

export const WorkspaceEditionBadge = observer(function WorkspaceEditionBadge() {
  // plane hooks
  const { t } = useTranslation();
  // platform
  const { isMobile } = usePlatformOS();
  const versionLabel = useInstanceVersionLabel();

  return (
    <Tooltip
      label={versionLabel ? `${versionLabel} · ${t("home.star_us_on_github")}` : t("home.star_us_on_github")}
      disabled={isMobile}
    >
      <Button
        variant="tertiary"
        size="lg"
        stretch="auto"
        label="Pi-Plane"
        onClick={() => window.open(PI_PLANE_REPO_URL, "_blank", "noopener,noreferrer")}
      />
    </Tooltip>
  );
});
