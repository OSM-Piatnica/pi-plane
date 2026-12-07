/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useCallback, useMemo } from "react";
import { useParams } from "next/navigation";
import { WIKI_SIDEBAR_EXPANDED_KEY } from "@plane/constants";
import { useLocalStorage } from "@plane/hooks";
import { useTranslation } from "@plane/i18n";
import { setToast } from "@plane/blocks/toast";
import { EPageStoreType, usePageStore } from "@/hooks/store";
import { useAppRouter } from "@/hooks/use-app-router";

/** The workspace wiki store (`docs/wiki.md`) */
export const useWikiPages = () => usePageStore(EPageStoreType.WORKSPACE);

/** The slug of the open workspace, as a string */
export const useWikiSlug = (): string => useParams().workspaceSlug?.toString() ?? "";

/** Creates a workspace page (under a parent, or at the top) and opens it */
export const useCreateWikiPage = () => {
  const { t } = useTranslation();
  const router = useAppRouter();
  const slug = useWikiSlug();
  const { createPage } = useWikiPages();
  return useCallback(
    async (parentId: string | null = null) => {
      try {
        const page = await createPage({ name: "", parent: parentId });
        if (page?.id) router.push(`/${slug}/wiki/${page.id}`);
      } catch {
        setToast({ type: "error", title: t("toast.error"), message: t("wiki_app.create_failed") });
      }
    },
    [createPage, router, slug, t]
  );
};

/** The branches of the sidebar tree that are open, kept per workspace on this device */
export const useWikiExpanded = (slug: string) => {
  const { storedValue, setValue } = useLocalStorage<string[]>(`${WIKI_SIDEBAR_EXPANDED_KEY}_${slug}`, []);
  const expanded = useMemo(() => new Set(storedValue ?? []), [storedValue]);
  const toggle = useCallback(
    (id: string) => {
      const next = new Set(expanded);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      setValue([...next]);
    },
    [expanded, setValue]
  );
  const expandAll = useCallback(
    (ids: string[]) => {
      if (ids.every((id) => expanded.has(id))) return;
      setValue([...new Set([...expanded, ...ids])]);
    },
    [expanded, setValue]
  );
  return { expanded, toggle, expandAll };
};
