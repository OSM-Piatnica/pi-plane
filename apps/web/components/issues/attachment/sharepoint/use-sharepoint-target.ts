/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import useSWR from "swr";
import { EUserPermissions, EUserPermissionsLevel } from "@plane/constants";
import type { TDocumentAttachmentTarget } from "@plane/types";
// hooks
import { useUserPermissions } from "@/hooks/store/user";
// services
import { DocumentAttachmentService } from "@/services/document/document-attachment.service";

export const documentAttachmentService = new DocumentAttachmentService();

/**
 * Whether "Upload to SharePoint" and "Link SharePoint file" are offered for a work item, from the API. Guests never
 * get them (the API refuses them), so nothing is asked for them. Undefined until the answer is there, and when the
 * question fails: the actions stay hidden then, and native attachments work as before.
 */
export const useSharePointTarget = (
  workspaceSlug: string,
  projectId: string,
  issueId: string
): TDocumentAttachmentTarget | undefined => {
  const { allowPermissions } = useUserPermissions();
  const mayAsk = allowPermissions(
    [EUserPermissions.ADMIN, EUserPermissions.MEMBER],
    EUserPermissionsLevel.PROJECT,
    workspaceSlug,
    projectId
  );
  const { data } = useSWR(
    mayAsk && workspaceSlug && projectId && issueId ? `SHAREPOINT_ATTACHMENT_TARGET_${projectId}` : null,
    () => documentAttachmentService.getTarget(workspaceSlug, projectId, issueId),
    { revalidateOnFocus: false, shouldRetryOnError: false }
  );
  return data;
};
