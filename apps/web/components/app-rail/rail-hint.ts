/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { APP_RAIL_HINT_DISMISSED_STORAGE_KEY_PREFIX } from "@plane/constants";

type TStorage = Pick<Storage, "getItem" | "setItem">;

// reading `window.localStorage` itself throws when the browser blocks storage
const getBrowserStorage = (): TStorage | undefined => {
  try {
    return typeof window === "undefined" ? undefined : window.localStorage;
  } catch {
    return undefined;
  }
};

export const getRailHintStorageKey = (userId: string): string =>
  `${APP_RAIL_HINT_DISMISSED_STORAGE_KEY_PREFIX}${userId}`;

/** Whether the person dismissed the hint on this device. Blocked storage reads as "not dismissed". */
export const isRailHintDismissed = (userId: string, storage: TStorage | undefined = getBrowserStorage()): boolean => {
  try {
    return storage?.getItem(getRailHintStorageKey(userId)) === "1";
  } catch {
    return false;
  }
};

/** Returns false when the choice could not be stored (the hint then only stays hidden until reload) */
export const dismissRailHint = (userId: string, storage: TStorage | undefined = getBrowserStorage()): boolean => {
  try {
    if (!storage) return false;
    storage.setItem(getRailHintStorageKey(userId), "1");
    return true;
  } catch {
    return false;
  }
};

type TRailHintInput = {
  userId: string | undefined;
  /** the rail is on screen: more than one app, and not undocked */
  isRailVisible: boolean;
  appCount: number;
  isDismissed: boolean;
};

/** The hint is for a person whose rail is on screen with two or more apps, until they dismiss it */
export const shouldShowAppRailHint = ({ userId, isRailVisible, appCount, isDismissed }: TRailHintInput): boolean =>
  Boolean(userId) && isRailVisible && appCount >= 2 && !isDismissed;
