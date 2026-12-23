/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { describe, expect, it, vi } from "vitest";
import { EUserPermissions, EUserPermissionsLevel } from "@plane/constants";
import { useCanUploadVersion } from "@/components/acceptance/use-can-upload-version";

const allowPermissions = vi.hoisted(() => vi.fn(() => true));

vi.mock("@/hooks/store/user", () => ({ useUserPermissions: () => ({ allowPermissions }) }));

describe("useCanUploadVersion", () => {
  it("asks about the acceptance's own project, not the one in the address", () => {
    expect(useCanUploadVersion("osm", "project-1")).toBe(true);
    expect(allowPermissions).toHaveBeenCalledWith(
      [EUserPermissions.ADMIN, EUserPermissions.MEMBER],
      EUserPermissionsLevel.PROJECT,
      "osm",
      "project-1"
    );
  });
});
