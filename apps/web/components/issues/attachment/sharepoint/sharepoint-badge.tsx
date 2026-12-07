/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { Badge } from "@makeplane/propel/components/badge";
import { Tooltip } from "@makeplane/propel/components/tooltip";
import { useTranslation } from "@plane/i18n";
import type { TIssueAttachment } from "@plane/types";

/** "SharePoint" next to a file that is kept in a SharePoint library; says when its stored copy does not match. */
export function SharePointBadge(props: { attachment: TIssueAttachment }) {
  const { attachment } = props;
  const { t } = useTranslation();
  const mismatch = attachment.checksum_status === "mismatch";
  const label = attachment.document_version
    ? t("sharepoint_attachments.badge_version", { number: attachment.document_version })
    : t("sharepoint_attachments.badge");
  return (
    <Tooltip label={mismatch ? t("sharepoint_attachments.checksum_mismatch") : t("sharepoint_attachments.badge_hint")}>
      <span className="shrink-0">
        <Badge variant={mismatch ? "danger" : "brand"} size="sm" label={label} />
      </span>
    </Tooltip>
  );
}
