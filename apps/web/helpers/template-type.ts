/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

/** The type a form has after a template is applied: the template's own, else the one the person already chose. */
export const resolveTemplateTypeId = (
  templateTypeId: string | null | undefined,
  currentTypeId: string | null | undefined
): string | null => templateTypeId || currentTypeId || null;
