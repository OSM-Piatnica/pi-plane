/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

/**
 * The deepest nesting of workspace wiki pages; a root page is at depth 1. The API enforces the same limit
 * (`MAX_WIKI_DEPTH` in `apps/api/plane/utils/wiki.py`); the web app uses it to offer only moves that fit.
 */
export const MAX_WIKI_DEPTH = 8;

/** `localStorage` key of the folded branches of the wiki sidebar, per workspace */
export const WIKI_SIDEBAR_EXPANDED_KEY = "WIKI_SIDEBAR_EXPANDED";
