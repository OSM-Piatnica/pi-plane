/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useCallback } from "react";
import { observer } from "mobx-react";
import { useParams } from "next/navigation";
import useSWR from "swr";
import { useTranslation } from "@plane/i18n";
import { ContentWrapper } from "@/components/core/content-wrapper";
import { LiteHome } from "@/components/lite/home";
import { LitePageHeader } from "@/components/lite/page-header";
import { LitePeekOverview } from "@/components/lite/peek-overview";
import { useLite } from "@/hooks/store/use-lite";

/** The Lite home, "Today and next" (`docs/lite.md`) */
function LiteHomePage() {
  const { t } = useTranslation();
  const { workspaceSlug } = useParams();
  const slug = workspaceSlug?.toString() ?? "";
  const { fetchFocus } = useLite();
  const { error, mutate, isValidating } = useSWR(slug ? `LITE_FOCUS_${slug}` : null, () => fetchFocus(slug), {
    revalidateOnFocus: true,
  });
  const refresh = useCallback(() => void mutate(), [mutate]);

  return (
    <>
      <LitePageHeader title={t("lite.home.title")} isRefreshing={isValidating} onRefresh={refresh} />
      <ContentWrapper>
        <LiteHome workspaceSlug={slug} hasError={!!error} />
      </ContentWrapper>
      <LitePeekOverview onClose={refresh} />
    </>
  );
}

export default observer(LiteHomePage);
