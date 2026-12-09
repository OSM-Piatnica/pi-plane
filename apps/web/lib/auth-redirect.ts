/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

export function redirectToSignIn(location: Pick<Location, "pathname" | "search" | "hash" | "replace">) {
  if (location.pathname === "/") return;

  const nextPath = `${location.pathname}${location.search}${location.hash}`;
  location.replace(`/?next_path=${encodeURIComponent(nextPath)}`);
}
