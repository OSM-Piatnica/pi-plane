/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useContext } from "react";
import { StoreContext } from "@/lib/store-context";
import type { IDocumentAnnotationStore } from "@/store/document-annotation.store";

export const useDocumentAnnotation = (): IDocumentAnnotationStore => {
  const context = useContext(StoreContext);
  if (context === undefined) throw new Error("useDocumentAnnotation must be used within StoreProvider");
  return context.documentAnnotation;
};
