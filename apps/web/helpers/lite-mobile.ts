/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

/**
 * The layout decisions of the Lite app on a phone (`docs/lite.md`, "On a phone"). The rules that are plain Tailwind
 * classes stay in the components; what is a decision (where "narrow" starts, how many cards a column renders, when
 * the sidebar button shows) lives here so it can be tested without a browser.
 */

/** Below this width (Tailwind's `md`, also where the shell collapses its sidebar) Lite uses the phone layout */
export const LITE_PHONE_BREAKPOINT = 768;

/** The smallest tap target of a main action on a phone, in CSS pixels */
export const LITE_TOUCH_TARGET_PX = 44;

/**
 * Tailwind classes that make a control at least `LITE_TOUCH_TARGET_PX` high on a phone; `min-h-11` is 11 x 4px.
 * Written out in full so Tailwind finds them. Desktop sizes are untouched (`max-md:`).
 */
export const LITE_TOUCH_CLASS = "max-md:min-h-11";
/** The same for a control that is also narrow, an icon button */
export const LITE_TOUCH_SQUARE_CLASS = "max-md:min-h-11 max-md:min-w-11";
/**
 * For the buttons of `@makeplane/propel`, which take no `className`: put these on their wrapper, and every button
 * inside it is 44px high on a phone (a `min-height` beats the button's own height). The square one is for icon buttons.
 */
export const LITE_TOUCH_BUTTONS_CLASS = "max-md:[&_button]:min-h-11";
export const LITE_TOUCH_SQUARE_BUTTONS_CLASS = "max-md:[&_button]:min-h-11 max-md:[&_button]:min-w-11";
/**
 * A text field on a phone: 44px high and 16px text, because iOS zooms the page in when a field with smaller text is
 * focused, and the zoom does not go back by itself
 */
export const LITE_TOUCH_FIELD_CLASS = "max-md:min-h-11 max-md:text-16";

/** Cards one board column renders on a phone before "show more"; the columns are stacked there, so it bounds the scroll */
export const LITE_BOARD_PHONE_COLUMN_LIMIT = 8;

/** Whether a width in CSS pixels gets the phone layout */
export const isLitePhoneWidth = (width: number): boolean => width < LITE_PHONE_BREAKPOINT;

/** The media query that matches the phone layout, for `matchMedia` */
export const LITE_PHONE_MEDIA_QUERY = `(max-width: ${LITE_PHONE_BREAKPOINT - 1}px)`;

/** How many cards a column renders: all on a larger screen, a bounded number on a phone; `Infinity` for no bound */
export const getLiteBoardColumnLimit = (isPhone: boolean): number =>
  isPhone ? LITE_BOARD_PHONE_COLUMN_LIMIT : Number.POSITIVE_INFINITY;

/** The cards a column renders under a limit, and how many are left behind "show more" */
export function limitLiteColumnIssues<T>(
  issues: readonly T[],
  limit: number,
  isExpanded: boolean
): { shown: readonly T[]; hiddenCount: number } {
  if (isExpanded || issues.length <= limit) return { shown: issues, hiddenCount: 0 };
  return { shown: issues.slice(0, limit), hiddenCount: issues.length - limit };
}

/** Whether a path belongs to the Lite app: `/:workspaceSlug/my-tasks` and below it */
export const isLiteAppPath = (pathname: string, workspaceSlug: string | undefined): boolean => {
  if (!workspaceSlug) return false;
  const base = `/${workspaceSlug}/my-tasks`;
  return pathname === base || pathname.startsWith(`${base}/`);
};

/**
 * Whether the page header shows the button that opens the collapsed sidebar. The Projects app hides it on a project or
 * a work item, whose navigation is its own; Lite has no such navigation, and its work item address carries a
 * `workItem` parameter too, so without this a phone could never get back to the home from a work item opened from an
 * email.
 */
export function shouldShowSidebarToggle(args: {
  isAccordionNavigation: boolean;
  projectId: string | undefined;
  workItem: string | undefined;
  isLiteApp: boolean;
}): boolean {
  const { isAccordionNavigation, projectId, workItem, isLiteApp } = args;
  return isAccordionNavigation || isLiteApp || (!projectId && !workItem);
}
