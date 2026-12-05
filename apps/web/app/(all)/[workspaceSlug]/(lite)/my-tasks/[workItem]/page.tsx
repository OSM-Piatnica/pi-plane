/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useCallback } from "react";
import { observer } from "mobx-react";
import { useParams } from "next/navigation";
import useSWR from "swr";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { ContentWrapper } from "@/components/core/content-wrapper";
import { LiteWorkItemDetail } from "@/components/lite/detail/work-item-detail";
import { LitePageHeader } from "@/components/lite/page-header";
import { getProjectsWorkItemPath, parseLiteWorkItemKey } from "@/helpers/lite-detail";
import { useIssueDetail } from "@/hooks/store/use-issue-detail";
import { useMember } from "@/hooks/store/use-member";
import { useProject } from "@/hooks/store/use-project";
import { useProjectState } from "@/hooks/store/use-project-state";
import { useUserPermissions } from "@/hooks/store/user";

/**
 * The simple work item detail of Lite at `/:workspaceSlug/my-tasks/<KEY>-<n>/` (`docs/lite.md`). The address is the
 * work item's key, as in the Projects app, so it can be shared and opened from an email. What the person may see is
 * decided by the same API call as in the Projects app: a work item they may not see is "not available" here too.
 */
function LiteWorkItemPage() {
  const { t } = useTranslation();
  const { workspaceSlug, workItem } = useParams();
  const slug = workspaceSlug?.toString() ?? "";
  const key = parseLiteWorkItemKey(workItem?.toString());
  const { fetchIssueWithIdentifier } = useIssueDetail();
  const { fetchProjectDetails } = useProject();
  const { fetchUserProjectInfo } = useUserPermissions();
  const { fetchProjectStates } = useProjectState();
  const {
    project: { fetchProjectMembers },
  } = useMember();

  // the work item, then the project data the editors and selects of the detail read (not cycles, modules or views)
  const { data, error, mutate, isValidating } = useSWR(
    key ? `LITE_WORK_ITEM_${slug}_${key.identifier}_${key.sequenceId}` : null,
    async () => {
      if (!key) return undefined;
      const issue = await fetchIssueWithIdentifier(slug, key.identifier, key.sequenceId);
      if (issue?.project_id) {
        await Promise.all([
          fetchProjectDetails(slug, issue.project_id),
          fetchUserProjectInfo(slug, issue.project_id),
          fetchProjectMembers(slug, issue.project_id),
          fetchProjectStates(slug, issue.project_id),
        ]).catch(() => undefined);
      }
      return issue;
    },
    { revalidateOnFocus: false }
  );
  const refresh = useCallback(() => void mutate(), [mutate]);
  const title = key ? `${key.identifier}-${key.sequenceId}` : (workItem?.toString() ?? "");

  const body = () => {
    if (!key || (error && !data)) {
      return (
        <div className="mx-auto flex max-w-xl flex-col gap-2 p-6">
          <h1 className="text-h5-medium text-primary">{t("lite.detail.unavailable_title")}</h1>
          <p className="text-13 text-tertiary">{t("lite.detail.unavailable_description")}</p>
          {key && (
            <a
              href={getProjectsWorkItemPath(slug, key.identifier, key.sequenceId)}
              className="text-13 text-accent-primary hover:underline"
            >
              {t("lite.detail.open_in_projects")}
            </a>
          )}
        </div>
      );
    }
    if (!data?.id || !data.project_id)
      return (
        <Loader className="mx-auto flex max-w-3xl flex-col gap-4 p-4 md:p-6">
          <Loader.Item height="32px" width="60%" />
          <Loader.Item height="120px" />
          <Loader.Item height="48px" />
        </Loader>
      );
    return <LiteWorkItemDetail workspaceSlug={slug} projectId={data.project_id} issueId={data.id} />;
  };

  return (
    <>
      <LitePageHeader title={title} isRefreshing={isValidating} onRefresh={refresh} />
      <ContentWrapper>{body()}</ContentWrapper>
    </>
  );
}

export default observer(LiteWorkItemPage);
