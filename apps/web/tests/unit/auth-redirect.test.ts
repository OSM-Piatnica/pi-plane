/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { expect, it, vi } from "vitest";
import { redirectToPath, redirectToSignIn } from "../../lib/auth-redirect";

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

const origin = "https://plane.example.test";

it("loads the workspace after sign-in with its canonical trailing slash", () => {
  const replace = vi.fn();
  const location = { origin, pathname: "/", search: "?next_path=%2Fosm", hash: "", replace };

  expect(redirectToPath(location, "/osm")).toBe(true);
  expect(replace).toHaveBeenCalledExactlyOnceWith("/osm/");
});

it("uses the default workspace short link and preserves the query and fragment", () => {
  const replace = vi.fn();
  const location = { origin, pathname: "/", search: "", hash: "", replace };

  expect(redirectToPath(location, "/osm/browse/PROJ-7?tab=details#activity", "osm")).toBe(true);
  expect(replace).toHaveBeenCalledExactlyOnceWith("/i/PROJ-7/?tab=details#activity");
});

it("does not reload when the current address already matches the canonical destination", () => {
  const replace = vi.fn();
  const location = { origin, pathname: "/onboarding/", search: "", hash: "", replace };

  expect(redirectToPath(location, "/onboarding")).toBe(true);
  expect(replace).not.toHaveBeenCalled();
});

it.each(["https://example.test/workspace/", "//example.test/workspace/"])(
  "rejects a destination outside the app origin",
  (path) => {
    const replace = vi.fn();
    const location = { origin, pathname: "/", search: "", hash: "", replace };

    expect(redirectToPath(location, path)).toBe(false);
    expect(replace).not.toHaveBeenCalled();
  }
);
