/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useEffect, useState } from "react";
import { observer } from "mobx-react";
import { Button } from "@makeplane/propel/components/button";
import { useTranslation } from "@plane/i18n";
import { cn, countActiveFilters } from "@plane/utils";
import { APPROVAL_LIST_VIEWS } from "@/helpers/approvals";
import { useApprovalList } from "@/hooks/store/use-approval-list";

const SEARCH_DELAY_MS = 300;

/** The search box: the text is sent to the list a moment after the person stops typing */
function SearchBox() {
  const { t } = useTranslation();
  const { filters, setFilters } = useApprovalList();
  const [text, setText] = useState(filters.search);

  useEffect(() => setText(filters.search), [filters.search]);
  useEffect(() => {
    if (text === filters.search) return;
    const timer = setTimeout(() => setFilters({ search: text }), SEARCH_DELAY_MS);
    return () => clearTimeout(timer);
  }, [text, filters.search, setFilters]);

  return (
    <input
      type="search"
      className="h-8 min-w-48 flex-1 rounded-md border border-subtle bg-surface-1 px-2 text-13 text-primary placeholder:text-placeholder"
      aria-label={t("approvals_app.search_label")}
      placeholder={t("approvals_app.search_placeholder")}
      value={text}
      onChange={(event) => setText(event.target.value)}
    />
  );
}

/** Cards, Board and List */
const ViewToggle = observer(function ViewToggle() {
  const { t } = useTranslation();
  const { view, setView } = useApprovalList();
  return (
    <div
      className="flex overflow-hidden rounded-md border border-subtle"
      role="group"
      aria-label={t("approvals_app.views.label")}
    >
      {APPROVAL_LIST_VIEWS.map((item) => (
        <button
          key={item}
          type="button"
          aria-pressed={view === item}
          className={cn(
            "h-8 px-3 text-13",
            view === item ? "bg-layer-transparent-active text-primary" : "text-secondary"
          )}
          onClick={() => setView(item)}
        >
          {t(`approvals_app.views.${item}`)}
        </button>
      ))}
    </div>
  );
});

type Props = { isFiltersOpen: boolean; onToggleFilters: () => void };

/** Search, the view toggle and the button that opens the filters */
export const ApprovalsToolbar = observer(function ApprovalsToolbar(props: Props) {
  const { isFiltersOpen, onToggleFilters } = props;
  const { t } = useTranslation();
  const { filters } = useApprovalList();
  const active = countActiveFilters({ ...filters, search: "" });
  return (
    <div className="flex flex-wrap items-center gap-2">
      <SearchBox />
      <Button
        variant={isFiltersOpen ? "primary" : "secondary"}
        size="md"
        stretch="auto"
        label={
          active > 0 ? t("approvals_app.filters.button_active", { count: active }) : t("approvals_app.filters.button")
        }
        aria-expanded={isFiltersOpen}
        onClick={onToggleFilters}
      />
      <ViewToggle />
    </div>
  );
});
