/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

// plane imports
import type { TProcedureReference, TProcedureReferenceKey } from "@plane/types";

/** The schemes a link to the document of a procedure may have; the server refuses any other. */
const PROCEDURE_URL_SCHEMES = new Set(["http:", "https:"]);

/**
 * Whether a link to the document of a procedure may be saved and opened: empty, or an http(s) address with a host.
 * The server checks the same (`clean_procedure_url`); this is for the form, and for not rendering anything else.
 */
export const isValidProcedureUrl = (value: string | null | undefined): boolean => {
  const text = (value ?? "").trim();
  if (!text) return true;
  try {
    const url = new URL(text);
    return PROCEDURE_URL_SCHEMES.has(url.protocol) && url.hostname !== "";
  } catch {
    return false;
  }
};

/** The link to open from the project header, or null when there is none or it is not http(s). */
export const getSafeProcedureUrl = (value: string | null | undefined): string | null => {
  const text = (value ?? "").trim();
  return text && isValidProcedureUrl(text) ? text : null;
};

/** The text of the procedure badge in the project header ("Procedure 8"), or null when the project has neither. */
export const getProcedureBadgeVersion = (version: string | null | undefined): string | null => {
  const text = (version ?? "").trim();
  return text || null;
};

const collator = new Intl.Collator(undefined, { numeric: true, sensitivity: "base" });

/**
 * The distinct values of one key across the references of a project, in natural order (4.2.10 after 4.2.9), for
 * the options of a filter.
 */
export const getProcedureReferenceValues = (
  references: Record<string, TProcedureReference> | undefined,
  key: TProcedureReferenceKey
): string[] => {
  const values = new Set<string>();
  for (const reference of Object.values(references ?? {})) {
    const value = reference?.[key]?.trim();
    if (value) values.add(value);
  }
  return [...values].toSorted((a, b) => collator.compare(a, b));
};
