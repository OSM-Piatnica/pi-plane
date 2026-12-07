/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useEffect, useRef, useState } from "react";
import { observer } from "mobx-react";
import { EActivityFilterType, E_SORT_ORDER, EUserPermissions, EUserPermissionsLevel } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import type { EditorRefApi } from "@plane/editor";
import type { TNameDescriptionLoader } from "@plane/types";
import { EFileAssetType, EIssueServiceType } from "@plane/types";
import { getIssueTypeKind, isSystemManagedKind } from "@plane/utils";
import { CommentCreate } from "@/components/comments/comment-create";
import { DescriptionInput } from "@/components/editor/rich-text/description-input";
import { IssueActivityCommentRoot } from "@/components/issues/issue-detail/issue-activity/activity-comment-root";
import { useWorkItemCommentOperations } from "@/components/issues/issue-detail/issue-activity/helper";
import { IssueAttachmentActionButton } from "@/components/issues/issue-detail-widgets/attachments/quick-action-button";
import { IssueAttachmentsCollapsibleContent } from "@/components/issues/issue-detail-widgets/attachments/content";
import { NameDescriptionUpdateStatus } from "@/components/issues/issue-update-status";
import { IssueTitleInput } from "@/components/issues/title-input";
import { getProjectsWorkItemPath } from "@/helpers/lite-detail";
import { LITE_TOUCH_CLASS } from "@/helpers/lite-mobile";
import { useIssueDetail } from "@/hooks/store/use-issue-detail";
import { useProject } from "@/hooks/store/use-project";
import { useUserPermissions } from "@/hooks/store/user";
import useReloadConfirmations from "@/hooks/use-reload-confirmation";
import { useWorkspaceIssueTypes } from "@/hooks/use-workspace-issue-types";
import { LiteDetailChecklist } from "./checklist";
import { LiteDetailProperties } from "./properties";
import { LiteDetailRelations } from "./relations";
import { LiteReviewDecision } from "./review-decision";
import { useLiteDetailOperations } from "./use-detail-operations";

type Props = {
  workspaceSlug: string;
  projectId: string;
  issueId: string;
};

const COMMENT_FILTERS = [EActivityFilterType.COMMENT];

/**
 * The simple work item detail of Lite (`docs/lite.md`): title, description, state, assignee and dates, the checklist
 * of sub-items, what blocks it and what it blocks, attachments, comments, and the decision when it is a review.
 * Everything comes from the stores, editors and services of the full detail; only the presentation is new. No cycles,
 * modules, estimates, labels, properties or activity filters.
 */
export const LiteWorkItemDetail = observer(function LiteWorkItemDetail(props: Props) {
  const { workspaceSlug, projectId, issueId } = props;
  const { t } = useTranslation();
  const editorRef = useRef<EditorRefApi>(null);
  const [isSubmitting, setIsSubmitting] = useState<TNameDescriptionLoader>("saved");
  const {
    issue: { getIssueById },
  } = useIssueDetail();
  const { getProjectIdentifierById } = useProject();
  const { allowPermissions } = useUserPermissions();
  const { typeMap } = useWorkspaceIssueTypes(workspaceSlug);
  const { setShowAlert } = useReloadConfirmations(isSubmitting === "submitting");
  const issueOperations = useLiteDetailOperations();
  const commentOperations = useWorkItemCommentOperations(workspaceSlug, projectId, issueId);
  const issue = getIssueById(issueId);

  useEffect(() => {
    if (isSubmitting === "submitted") {
      setShowAlert(false);
      const timeoutId = setTimeout(() => setIsSubmitting("saved"), 2000);
      return () => clearTimeout(timeoutId);
    } else if (isSubmitting === "submitting") setShowAlert(true);
  }, [isSubmitting, setShowAlert]);

  if (!issue) return null;

  const isEditable = allowPermissions(
    [EUserPermissions.ADMIN, EUserPermissions.MEMBER],
    EUserPermissionsLevel.PROJECT,
    workspaceSlug,
    projectId
  );
  const kind = getIssueTypeKind(issue.type_id ? typeMap[issue.type_id] : undefined);
  const identifier = getProjectIdentifierById(issue.project_id);
  const disabled = !isEditable;

  return (
    <div className="group/detail mx-auto flex w-full max-w-3xl flex-col gap-6 p-4 md:p-6">
      <header className="space-y-2">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="text-13 font-medium text-tertiary">{`${identifier}-${issue.sequence_id}`}</span>
          <div className="flex flex-wrap items-center gap-x-3">
            <NameDescriptionUpdateStatus isSubmitting={isSubmitting} />
            <a
              href={getProjectsWorkItemPath(workspaceSlug, identifier, issue.sequence_id)}
              className={`inline-flex items-center text-13 font-medium text-accent-primary hover:underline ${LITE_TOUCH_CLASS}`}
            >
              {t("lite.detail.open_in_projects")}
            </a>
          </div>
        </div>
        <IssueTitleInput
          workspaceSlug={workspaceSlug}
          projectId={projectId}
          issueId={issue.id}
          isSubmitting={isSubmitting}
          setIsSubmitting={setIsSubmitting}
          issueOperations={issueOperations}
          disabled={disabled}
          value={issue.name}
        />
      </header>

      {kind === "review" && issue.parent_id && (
        <LiteReviewDecision
          workspaceSlug={workspaceSlug}
          projectId={projectId}
          issueId={issue.id}
          acceptanceIssueId={issue.parent_id}
        />
      )}
      {kind === "approval" && <p className="text-13 text-tertiary">{t("lite.detail.approval_note")}</p>}

      <LiteDetailProperties
        workspaceSlug={workspaceSlug}
        projectId={projectId}
        issueId={issueId}
        issueOperations={issueOperations}
        disabled={disabled}
        isStateManaged={isSystemManagedKind(kind)}
      />

      <DescriptionInput
        issueSequenceId={issue.sequence_id}
        containerClassName="-ml-6 border-none p-0! pl-6!"
        disabled={disabled}
        editorRef={editorRef}
        entityId={issue.id}
        fileAssetType={EFileAssetType.ISSUE_DESCRIPTION}
        initialValue={issue.description_html}
        key={issue.id}
        onSubmit={async (value, isMigrationUpdate) => {
          await issueOperations.update(workspaceSlug, projectId, issue.id, {
            description_html: value.description_html,
            ...(isMigrationUpdate ? { skip_activity: "true" } : {}),
          });
        }}
        projectId={projectId}
        setIsSubmitting={setIsSubmitting}
        workspaceSlug={workspaceSlug}
      />

      <LiteDetailChecklist
        workspaceSlug={workspaceSlug}
        projectId={projectId}
        parentIssueId={issueId}
        disabled={disabled}
      />

      <LiteDetailRelations workspaceSlug={workspaceSlug} issueId={issueId} />

      <section aria-labelledby="lite-detail-attachments" className="space-y-2">
        <div className="flex items-center justify-between gap-2 max-md:[&_button]:min-h-11">
          <h2 id="lite-detail-attachments" className="text-h5-medium text-primary">
            {t("common.attachments")}
          </h2>
          {!disabled && (
            <IssueAttachmentActionButton
              workspaceSlug={workspaceSlug}
              projectId={projectId}
              issueId={issueId}
              issueServiceType={EIssueServiceType.ISSUES}
              disabled={disabled}
            />
          )}
        </div>
        <IssueAttachmentsCollapsibleContent
          workspaceSlug={workspaceSlug}
          projectId={projectId}
          issueId={issueId}
          disabled={disabled}
        />
      </section>

      <section aria-labelledby="lite-detail-comments" className="space-y-3 max-md:[&_button[type=submit]]:min-h-11">
        <h2 id="lite-detail-comments" className="text-h5-medium text-primary">
          {t("common.comments")}
        </h2>
        <IssueActivityCommentRoot
          projectId={projectId}
          workspaceSlug={workspaceSlug}
          isIntakeIssue={false}
          issueId={issueId}
          selectedFilters={COMMENT_FILTERS}
          activityOperations={commentOperations}
          showAccessSpecifier={false}
          sortOrder={E_SORT_ORDER.ASC}
        />
        <CommentCreate
          workspaceSlug={workspaceSlug}
          entityId={issueId}
          activityOperations={commentOperations}
          showToolbarInitially
          projectId={projectId}
        />
      </section>
    </div>
  );
});
