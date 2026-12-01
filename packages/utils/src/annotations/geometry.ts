/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

// Drawing helpers from `dist/art-viewer.js` of the Studio opakowań v5 prototype: markers keep
// coordinates relative to the page (0 to 1), so they scale with it.

export type TRelativePoint = { x: number; y: number };
export type TRelativeRect = TRelativePoint & { w: number; h: number };

/** Smallest area kept when drawing, as a share of the page on each side; smaller drags are dropped. */
export const MIN_AREA_SIDE = 0.005;

/** A pointer position as a point relative to an element's box, clamped to it. */
export function normalizedPoint(
  rect: { left: number; top: number; width: number; height: number },
  x: number,
  y: number
): TRelativePoint {
  return {
    x: Math.max(0, Math.min(1, (x - rect.left) / rect.width)),
    y: Math.max(0, Math.min(1, (y - rect.top) / rect.height)),
  };
}

/** The rectangle spanned by two corners, whichever way it was dragged. */
export function rectangle(a: TRelativePoint, b: TRelativePoint): TRelativeRect {
  return { x: Math.min(a.x, b.x), y: Math.min(a.y, b.y), w: Math.abs(a.x - b.x), h: Math.abs(a.y - b.y) };
}

/** Whether a dragged rectangle is big enough to keep. */
export const isAreaLargeEnough = (rect: TRelativeRect): boolean => rect.w >= MIN_AREA_SIDE && rect.h >= MIN_AREA_SIDE;
