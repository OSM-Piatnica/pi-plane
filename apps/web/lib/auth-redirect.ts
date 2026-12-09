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

/**
 * Loads `path` as a new document, replacing the current history entry. Used where the
 * authentication state decides the page: a router transition started from render was restarted
 * on every re-render and never finished (blank page, progress bar stuck after SSO sign-in).
 */
export function redirectToPath(location: Pick<Location, "pathname" | "search" | "hash" | "replace">, path: string) {
  if (`${location.pathname}${location.search}${location.hash}` === path) return;

  location.replace(path);
}
