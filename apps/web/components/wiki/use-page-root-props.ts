/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useCallback, useMemo } from "react";
import type { TSearchEntityRequestPayload, TWebhookConnectionQueryParams } from "@plane/types";
import { EFileAssetType } from "@plane/types";
import type { TPageRootConfig, TPageRootHandlers } from "@/components/pages/editor/page-root";
import { useEditorConfig } from "@/hooks/editor";
import { useEditorAsset } from "@/hooks/store/use-editor-asset";
import { useWorkspace } from "@/hooks/store/use-workspace";
import { WorkspaceService } from "@/services/workspace.service";
import { WorkspacePageService } from "@/services/page";
import type { TWorkspacePage } from "@/store/pages/workspace-page";
import { useWikiPages } from "./hooks";

const workspaceService = new WorkspaceService();
const pageService = new WorkspacePageService();

/**
 * What the page editor needs for a workspace page: the handlers (versions, description, links), the file handlers
 * (images go to workspace-level assets, there is no project) and the collaboration socket parameters (the live
 * server answers a page without a project with the wiki endpoints, `docs/wiki.md`).
 */
export const useWikiPageRootProps = (workspaceSlug: string, page: TWorkspacePage) => {
  const { createPage } = useWikiPages();
  const { getWorkspaceBySlug } = useWorkspace();
  const { uploadEditorAsset, duplicateEditorAsset } = useEditorAsset();
  const { getEditorFileHandlers } = useEditorConfig();
  const { id, updateDescription } = page;
  const workspaceId = getWorkspaceBySlug(workspaceSlug)?.id ?? "";

  const fetchEntity = useCallback(
    async (payload: TSearchEntityRequestPayload) => await workspaceService.searchEntity(workspaceSlug, payload),
    [workspaceSlug]
  );

  const handlers: TPageRootHandlers = useMemo(
    () => ({
      create: createPage,
      fetchAllVersions: async (pageId) => await pageService.fetchAllVersions(workspaceSlug, pageId),
      fetchDescriptionBinary: async () =>
        id ? await pageService.fetchDescriptionBinary(workspaceSlug, id) : undefined,
      fetchEntity,
      fetchVersionDetails: async (pageId, versionId) =>
        await pageService.fetchVersionById(workspaceSlug, pageId, versionId),
      // the editor restores a version in the document itself; the API has no restore endpoint for either kind of page
      restoreVersion: async () => {},
      getRedirectionLink: (pageId) => (pageId ? `/${workspaceSlug}/wiki/${pageId}` : `/${workspaceSlug}/wiki`),
      updateDescription: updateDescription ?? (async () => {}),
    }),
    [createPage, fetchEntity, id, updateDescription, workspaceSlug]
  ) as TPageRootHandlers;

  const config: TPageRootConfig = useMemo(
    () => ({
      fileHandler: getEditorFileHandlers({
        uploadFile: async (blockId, file) => {
          const { asset_id } = await uploadEditorAsset({
            blockId,
            data: { entity_identifier: id ?? "", entity_type: EFileAssetType.PAGE_DESCRIPTION },
            file,
            workspaceSlug,
          });
          return asset_id;
        },
        duplicateFile: async (assetId: string) => {
          const { asset_id } = await duplicateEditorAsset({
            assetId,
            entityId: id,
            entityType: EFileAssetType.PAGE_DESCRIPTION,
            workspaceSlug,
          });
          return asset_id;
        },
        workspaceId,
        workspaceSlug,
      }),
    }),
    [getEditorFileHandlers, uploadEditorAsset, duplicateEditorAsset, id, workspaceId, workspaceSlug]
  );

  const webhookConnectionParams: TWebhookConnectionQueryParams = useMemo(
    () => ({ documentType: "project_page", workspaceSlug }),
    [workspaceSlug]
  );

  return { handlers, config, webhookConnectionParams };
};
