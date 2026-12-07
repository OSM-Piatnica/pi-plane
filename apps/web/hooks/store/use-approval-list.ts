/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useContext } from "react";
import { StoreContext } from "@/lib/store-context";
import type { IApprovalListStore } from "@/store/approval-list.store";

export const useApprovalList = (): IApprovalListStore => {
  const context = useContext(StoreContext);
  if (context === undefined) throw new Error("useApprovalList must be used within StoreProvider");
  return context.approvalList;
};
