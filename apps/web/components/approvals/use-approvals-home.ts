/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import { useSearchParams } from "next/navigation";
import useSWR from "swr";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import type { TApprovalListSection, TApprovalStatus } from "@plane/types";
import { APPROVAL_EXPORT_DUE_DATE_COLUMN, buildApprovalsCsv, buildApprovalsRows } from "@plane/utils";
import type { TApprovalsExportFormat } from "@/helpers/approvals";
import { downloadBlobFile, getApprovalsExportFileName, parseApprovalSection } from "@/helpers/approvals";
import { useApprovalList } from "@/hooks/store/use-approval-list";
import { useMember } from "@/hooks/store/use-member";
import { APPROVAL_CSV_LIMIT } from "@/store/approval-list.store";

const CSV_COLUMNS = ["key", "name", "stage", "version", "steps", "due_date", "owner", "approvers_now"] as const;

/**
 * What the list page needs: the section from the address, the list loaded again whenever the section, the view or a
 * filter changes (and when the person returns to the window), and the CSV export of what matches.
 */
export const useApprovalsHome = (workspaceSlug: string) => {
  const { t } = useTranslation();
  const store = useApprovalList();
  const { getUserDetails } = useMember();
  const searchParams = useSearchParams();
  const section: TApprovalListSection = parseApprovalSection(searchParams.get("section"));
  const [isExporting, setIsExporting] = useState(false);

  const key = workspaceSlug
    ? `APPROVALS_${workspaceSlug}_${section}_${store.view === "board"}_${JSON.stringify(store.filters)}`
    : null;
  const { mutate, isValidating } = useSWR(
    key,
    () => {
      store.setSection(section);
      return store.fetchList(workspaceSlug);
    },
    { revalidateOnFocus: true, keepPreviousData: true }
  );

  /** Saves what matches the section, the search and the filters as an Excel (default) or a CSV file */
  const exportApprovals = async (format: TApprovalsExportFormat = "xlsx") => {
    setIsExporting(true);
    try {
      const items = await store.fetchAllForExport(workspaceSlug);
      const labels = {
        headers: CSV_COLUMNS.map((column) => t(`approvals_app.csv.${column}`)),
        stage: (stage: TApprovalStatus) => t(`approvals_app.stages.${stage}`),
        person: (id: string) => getUserDetails(id)?.display_name ?? id,
      };
      const fileName = getApprovalsExportFileName(store.today, format);
      if (format === "csv") {
        downloadBlobFile(buildApprovalsCsv(items, labels), fileName, "text/csv;charset=utf-8");
      } else {
        // the writer of the Excel file loads when the first export is asked for, not with the page
        const { buildXlsx, XLSX_MIME_TYPE } = await import("@/helpers/approvals-xlsx");
        const content = buildXlsx(labels.headers, buildApprovalsRows(items, labels), {
          sheetName: t(`approvals_app.sections.${section}`),
          dateColumn: APPROVAL_EXPORT_DUE_DATE_COLUMN,
        });
        downloadBlobFile(content, fileName, XLSX_MIME_TYPE);
      }
      if (items.length >= APPROVAL_CSV_LIMIT)
        setToast({
          type: "info",
          title: t("approvals_app.export.title"),
          message: t("approvals_app.export.capped", { limit: APPROVAL_CSV_LIMIT }),
        });
    } catch {
      setToast({ type: "error", title: t("toast.error"), message: t("approvals_app.export.failed") });
    } finally {
      setIsExporting(false);
    }
  };

  return { section, isRefreshing: isValidating, refresh: () => void mutate(), exportApprovals, isExporting };
};
