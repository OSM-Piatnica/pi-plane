/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useSyncExternalStore } from "react";
import { LITE_PHONE_MEDIA_QUERY } from "@/helpers/lite-mobile";

const subscribe = (onChange: () => void) => {
  const query = window.matchMedia(LITE_PHONE_MEDIA_QUERY);
  query.addEventListener("change", onChange);
  return () => query.removeEventListener("change", onChange);
};

const getSnapshot = () => window.matchMedia(LITE_PHONE_MEDIA_QUERY).matches;

/** Whether the window is narrow enough for the phone layout of Lite; follows a rotation or a resize */
export const useLitePhone = (): boolean => useSyncExternalStore(subscribe, getSnapshot, () => false);
