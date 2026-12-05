/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { Button } from "@makeplane/propel/components/button";
import { useTranslation } from "@plane/i18n";
import type { TApprovalListOrder, TApprovalStatus } from "@plane/types";
import { APPROVAL_STAGES, countActiveFilters } from "@plane/utils";
import { useApprovalList } from "@/hooks/store/use-approval-list";
import { FilterDate, FilterSelect } from "./filters-parts";
import { usePersonOptions, useProjectOptions } from "./use-filter-options";

const ORDERS: TApprovalListOrder[] = ["due", "-updated", "name"];

/** The filters of the list: stage, project, owner, approver, due dates, overdue and the order */
export const ApprovalsFilters = observer(function ApprovalsFilters() {
  const { t } = useTranslation();
  const { filters, setFilters, clearFilters } = useApprovalList();
  const people = usePersonOptions();
  const projects = useProjectOptions();
  const stageOptions = APPROVAL_STAGES.map((stage) => ({ value: stage, label: t(`approvals_app.stages.${stage}`) }));
  const orderOptions = ORDERS.map((order) => ({ value: order, label: t(`approvals_app.filters.order.${order}`) }));

  return (
    <div className="flex flex-wrap items-end gap-3 rounded-md border border-subtle bg-layer-1 p-3">
      <FilterSelect
        label={t("approvals_app.filters.stage")}
        allLabel={t("approvals_app.filters.all_stages")}
        value={filters.stages[0]}
        options={stageOptions}
        onChange={(stage) => setFilters({ stages: stage ? [stage as TApprovalStatus] : [] })}
      />
      <FilterSelect
        label={t("approvals_app.filters.project")}
        allLabel={t("approvals_app.filters.all_projects")}
        value={filters.project}
        options={projects}
        onChange={(project) => setFilters({ project })}
      />
      <FilterSelect
        label={t("approvals_app.filters.owner")}
        allLabel={t("approvals_app.filters.anyone")}
        value={filters.owner}
        options={people}
        onChange={(owner) => setFilters({ owner })}
      />
      <FilterSelect
        label={t("approvals_app.filters.approver")}
        allLabel={t("approvals_app.filters.anyone")}
        value={filters.approver}
        options={people}
        onChange={(approver) => setFilters({ approver })}
      />
      <FilterDate
        label={t("approvals_app.filters.due_from")}
        value={filters.dueFrom}
        onChange={(dueFrom) => setFilters({ dueFrom })}
      />
      <FilterDate
        label={t("approvals_app.filters.due_to")}
        value={filters.dueTo}
        onChange={(dueTo) => setFilters({ dueTo })}
      />
      <label className="flex h-8 items-center gap-2 text-13 text-primary">
        <input
          type="checkbox"
          checked={filters.overdue}
          onChange={(event) => setFilters({ overdue: event.target.checked })}
        />
        {t("approvals_app.filters.overdue")}
      </label>
      <FilterSelect
        label={t("approvals_app.filters.sort")}
        allLabel={t("approvals_app.filters.order.due")}
        value={filters.orderBy === "due" ? undefined : filters.orderBy}
        options={orderOptions.filter((option) => option.value !== "due")}
        onChange={(order) => setFilters({ orderBy: (order as TApprovalListOrder | undefined) ?? "due" })}
      />
      {countActiveFilters(filters) > 0 && (
        <Button
          variant="ghost"
          size="md"
          stretch="auto"
          label={t("approvals_app.filters.clear")}
          onClick={clearFilters}
        />
      )}
    </div>
  );
});
