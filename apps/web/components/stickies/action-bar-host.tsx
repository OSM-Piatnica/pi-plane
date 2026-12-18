/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { lazy, Suspense } from "react";

// the sticky notes carry the rich text editor: fetched after the first paint, not with the page
const StickyActionBar = lazy(() => import("./action-bar").then((module) => ({ default: module.StickyActionBar })));

/** The sticky notes button in the bottom left corner of an app; place it in the app's `relative` frame */
export function StickyActionBarHost() {
  return (
    <div className="absolute bottom-0.5 left-3 z-20">
      <Suspense fallback={null}>
        <StickyActionBar />
      </Suspense>
    </div>
  );
}
