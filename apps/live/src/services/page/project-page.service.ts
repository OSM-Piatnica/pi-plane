/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { AppError } from "@/lib/errors";
import { PageService } from "./extended.service";

interface ProjectPageServiceParams {
  workspaceSlug: string | null;
  projectId: string | null;
  cookie: string | null;
  [key: string]: unknown;
}

export class ProjectPageService extends PageService {
  protected basePath: string;

  constructor(params: ProjectPageServiceParams) {
    super();
    const { workspaceSlug, projectId } = params;
    if (!workspaceSlug) throw new AppError("Missing required fields.");
    // validate cookie
    if (!params.cookie) throw new AppError("Cookie is required.");
    // set cookie
    this.setHeader("Cookie", params.cookie);
    // set base path. A page without a project is a workspace wiki page (`docs/wiki.md`): the access check answers
    // `project_id: null` for it, and its description and properties live under the wiki endpoints, which have
    // the same shape as the project ones below `/pages/`.
    const workspacePath = `/api/workspaces/${encodeURIComponent(workspaceSlug)}`;
    this.basePath = projectId ? `${workspacePath}/projects/${encodeURIComponent(projectId)}` : `${workspacePath}/wiki`;
  }
}
