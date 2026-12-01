/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { useTranslation } from "@plane/i18n";
import { ChatOutline } from "@makeplane/propel/icons";
// helpers
import { renderTaggedText } from "@/helpers/tagged-text";
// hooks
import { useIssueDetail } from "@/hooks/store/use-issue-detail";
// local imports
import { IssueActivityBlockComponent } from "./helpers/activity-block";

type TIssueAnnotationActivity = { activityId: string; ends: "top" | "bottom" | undefined };

const ACTIONS = new Set(["created", "replied", "edited", "resolved", "reopened", "deleted"]);

/**
 * A remark on a document of the work item was added, answered, changed, resolved, reopened or removed (C3). The
 * document is named as it was; the version number is in `old_value`, the page in `comment`.
 */
export const IssueAnnotationActivity = observer(function IssueAnnotationActivity(props: TIssueAnnotationActivity) {
  const { activityId, ends } = props;
  const {
    activity: { getActivityById },
  } = useIssueDetail();
  const { t } = useTranslation();

  const activity = getActivityById(activityId);
  if (!activity || !ACTIONS.has(activity.verb)) return <></>;

  return (
    <IssueActivityBlockComponent
      icon={<ChatOutline className="size-3.5 text-secondary" aria-hidden="true" />}
      activityId={activityId}
      ends={ends}
    >
      {renderTaggedText(
        t(`document_annotations.activity.${activity.verb}`, {
          version: activity.old_value ?? "",
          page: activity.comment ?? "",
        }),
        {
          document: () => <span className="font-medium text-primary">{activity.new_value}</span>,
        }
      )}
    </IssueActivityBlockComponent>
  );
});
