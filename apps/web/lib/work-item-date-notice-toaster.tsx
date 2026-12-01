/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useEffect } from "react";
// plane imports
import { useTranslation } from "@plane/i18n";
import { setToast } from "@plane/blocks/toast";
import { renderFormattedDate } from "@plane/utils";
// local imports
import type { TRelationWarningListener, TWorkItemDateNoticeListener } from "./work-item-date-notices";
import { onRelationWarnings, onWorkItemDateNotice } from "./work-item-date-notices";

/** Mounted once next to the global `Toast`. */
export function WorkItemDateNoticeToaster() {
  const { t } = useTranslation();

  useEffect(() => {
    const listener: TWorkItemDateNoticeListener = ({ notices, undo }) => {
      notices.forEach((notice) => {
        const date = renderFormattedDate(notice.date) ?? notice.date;
        if (notice.code === "finish_date_not_defaulted") {
          setToast({
            type: "info",
            title: t("issue.dates.notice.finish_not_defaulted"),
          });
          return;
        }
        const isDueDefaulted = notice.code === "due_date_defaulted";
        setToast({
          type: "info",
          title: t(isDueDefaulted ? "issue.dates.notice.due_defaulted" : "issue.dates.notice.finish_defaulted", {
            date,
          }),
          // Undo is also the inline opt-out: "set only finish" / "set only due".
          actionItems: undo ? [{ label: t("issue.dates.undo"), onClick: () => void undo() }] : undefined,
        });
      });
    };
    return onWorkItemDateNotice(listener);
  }, [t]);

  useEffect(() => {
    const listener: TRelationWarningListener = (warnings) => {
      setToast({
        type: "warning",
        title: t("date_modes.relation_warning_title"),
        message: warnings
          .map((warning) =>
            t("date_modes.relation_warning", { issue: warning.issue_ref, related: warning.related_ref })
          )
          .join(" "),
      });
    };
    return onRelationWarnings(listener);
  }, [t]);

  return null;
}
