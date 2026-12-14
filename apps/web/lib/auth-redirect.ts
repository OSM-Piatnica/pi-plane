/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { ensureTrailingSlash } from "../app/compat/next/helper";
import { normalizeDefaultWorkspacePath } from "../app/compat/next/route-policy";

export function redirectToSignIn(location: Pick<Location, "pathname" | "search" | "hash" | "replace">) {
  if (location.pathname === "/") return;

  const nextPath = `${location.pathname}${location.search}${location.hash}`;
  location.replace(`/?next_path=${encodeURIComponent(nextPath)}`);
}

/** Returns whether the destination was accepted, including when it is already open. */
export function redirectToPath(
  location: Pick<Location, "origin" | "pathname" | "search" | "hash" | "replace">,
  path: string,
  defaultWorkspaceSlug?: string
): boolean {
  if (!path.startsWith("/")) return false;

  let target: URL;
  try {
    target = new URL(path, location.origin);
  } catch {
    return false;
  }
  if (target.origin !== location.origin || target.pathname.startsWith("//")) return false;

  const normalized = normalizeDefaultWorkspacePath(
    `${target.pathname}${target.search}${target.hash}`,
    defaultWorkspaceSlug
  );
  const destination = ensureTrailingSlash(normalized);
  if (`${location.pathname}${location.search}${location.hash}` !== destination) {
    location.replace(destination);
  }
  return true;
}
