/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { expect, it, vi } from "vitest";
import { redirectToSignIn } from "../../lib/auth-redirect";

it.each([
  ["/osm/", "", ""],
  ["/osm/projects/", "?filter=open&view=mine", "#top"],
])("loads sign-in with the original destination %s", (pathname, search, hash) => {
  const replace = vi.fn();
  redirectToSignIn({ pathname, search, hash, replace });

  expect(replace).toHaveBeenCalledExactlyOnceWith(`/?next_path=${encodeURIComponent(pathname + search + hash)}`);
});

it("keeps the existing destination if already on sign-in", () => {
  const replace = vi.fn();
  redirectToSignIn({ pathname: "/", search: "?next_path=%2Fosm%2F", hash: "", replace });

  expect(replace).not.toHaveBeenCalled();
});
