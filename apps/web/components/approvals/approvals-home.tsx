/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import { observer } from "mobx-react";
import { Button } from "@makeplane/propel/components/button";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { countActiveFilters } from "@plane/utils";
import { useApprovalList } from "@/hooks/store/use-approval-list";
import { ApprovalBoard } from "./approval-board";
import { ApprovalCardItem } from "./approval-card";
import { ApprovalTable } from "./approval-table";
import { ApprovalsFilters } from "./approvals-filters";
import { ApprovalsToolbar } from "./approvals-toolbar";

/** The list in the view the person chose */
const ApprovalsResults = observer(function ApprovalsResults(props: { workspaceSlug: string }) {
  const { workspaceSlug } = props;
  const { view, cards, stageCounts } = useApprovalList();
  if (view === "board") return <ApprovalBoard workspaceSlug={workspaceSlug} cards={cards} counts={stageCounts} />;
  if (view === "list") return <ApprovalTable workspaceSlug={workspaceSlug} cards={cards} />;
  return (
    <div className="grid grid-cols-[repeat(auto-fill,minmax(15rem,1fr))] gap-3">
      {cards.map((card) => (
        <ApprovalCardItem key={card.id} workspaceSlug={workspaceSlug} card={card} />
      ))}
    </div>
  );
});

/** What the page says while there is nothing to show: loading, an error, or no acceptance for the filters */
const ApprovalsPlaceholder = observer(function ApprovalsPlaceholder() {
  const { t } = useTranslation();
  const { isLoading, error, items, filters, section } = useApprovalList();
  if (error && items.length === 0) return <p className="text-13 text-tertiary">{t("approvals_app.load_error")}</p>;
  if (isLoading && items.length === 0)
    return (
      <Loader className="flex flex-col gap-2">
        <Loader.Item height="96px" />
        <Loader.Item height="96px" />
        <Loader.Item height="96px" />
      </Loader>
    );
  if (items.length > 0 || isLoading) return null;
  const isFiltered = countActiveFilters(filters) > 0;
  return (
    <div className="mx-auto flex max-w-md flex-col gap-1 py-10 text-center">
      <h2 className="text-14 font-semibold text-primary">
        {t(isFiltered ? "approvals_app.empty.filtered_title" : `approvals_app.empty.title_${section}`)}
      </h2>
      <p className="text-13 text-tertiary">
        {t(isFiltered ? "approvals_app.empty.filtered_description" : `approvals_app.empty.description_${section}`)}
      </p>
    </div>
  );
});

/** Shown count, and "Show more" while the list has more than is loaded */
const ApprovalsFooter = observer(function ApprovalsFooter(props: { workspaceSlug: string }) {
  const { t } = useTranslation();
  const { items, total, hasMore, isLoadingMore, loadMore, view } = useApprovalList();
  if (items.length === 0) return null;
  return (
    <div className="flex items-center gap-3 text-12 text-tertiary">
      <span>{t("approvals_app.shown", { shown: items.length, total })}</span>
      {hasMore && (
        <Button
          variant="secondary"
          size="sm"
          stretch="auto"
          label={t("approvals_app.load_more")}
          loading={isLoadingMore}
          onClick={() => void loadMore(props.workspaceSlug)}
        />
      )}
      {hasMore && view === "board" && <span>{t("approvals_app.board_partial")}</span>}
    </div>
  );
});

/** The body of the Approvals list page: search and filters, then the cards, the board or the table */
export function ApprovalsHome(props: { workspaceSlug: string }) {
  const { workspaceSlug } = props;
  const [isFiltersOpen, setIsFiltersOpen] = useState(false);
  return (
    <div className="flex size-full flex-col gap-3 overflow-y-auto p-4 md:p-6">
      <ApprovalsToolbar isFiltersOpen={isFiltersOpen} onToggleFilters={() => setIsFiltersOpen((open) => !open)} />
      {isFiltersOpen && <ApprovalsFilters />}
      <ApprovalsPlaceholder />
      <ApprovalsResults workspaceSlug={workspaceSlug} />
      <ApprovalsFooter workspaceSlug={workspaceSlug} />
    </div>
  );
}
