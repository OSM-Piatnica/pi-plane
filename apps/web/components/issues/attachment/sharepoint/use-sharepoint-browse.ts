/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "@plane/i18n";
import type { TDocumentBrowseEntry } from "@plane/types";
// helpers
import { getSharePointAttachmentErrorMessage } from "@/helpers/sharepoint-attachment";
// local imports
import { documentAttachmentService } from "./use-sharepoint-target";

type TBrowseState = {
  path: string;
  entries: TDocumentBrowseEntry[];
  isLoading: boolean;
  error: string;
  open: (path: string) => void;
};

/** The folders and files of the project's SharePoint library, one folder at a time, from its root folder. */
export const useSharePointBrowse = (workspaceSlug: string, projectId: string, issueId: string): TBrowseState => {
  const { t } = useTranslation();
  const [path, setPath] = useState("");
  const [entries, setEntries] = useState<TDocumentBrowseEntry[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let isCurrent = true;
    setIsLoading(true);
    setError("");
    const load = async () => {
      try {
        const result = await documentAttachmentService.browse(workspaceSlug, projectId, issueId, path);
        if (isCurrent) setEntries(result.entries);
      } catch (failure) {
        if (!isCurrent) return;
        setEntries([]);
        setError(getSharePointAttachmentErrorMessage(failure, t("sharepoint_attachments.load_error"), t));
      } finally {
        if (isCurrent) setIsLoading(false);
      }
    };
    void load();
    return () => {
      isCurrent = false;
    };
  }, [workspaceSlug, projectId, issueId, path, t]);

  const open = useCallback((next: string) => setPath(next), []);
  return { path, entries, isLoading, error, open };
};
