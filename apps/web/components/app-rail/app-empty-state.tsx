/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import Link from "next/link";
import { useParams } from "next/navigation";
import { useTranslation } from "@plane/i18n";
import { getAppRailApp } from "./registry";

export type TAppEmptyStateLink = { label: string; href: string };

type Props = {
  /** what is missing, in a few words */
  title: string;
  /** what the page is for and why it is empty, in a sentence or two */
  description: string;
  /** the next step inside this app */
  action?: TAppEmptyStateLink;
  /** adds "Open Projects" for the case where the work to start from lives in the full Projects app */
  withProjectsLink?: boolean;
};

const LINK_CLASS = "text-13 font-medium text-accent-primary hover:underline";

/**
 * The empty state of a page of an app other than Projects: what the page is for, why it is empty and
 * one clear next step, optionally a link to the full Projects app. See "Empty states" in `docs/app-rail.md`.
 */
export function AppEmptyState({ title, description, action, withProjectsLink }: Props) {
  const { t } = useTranslation();
  const { workspaceSlug } = useParams();
  const slug = workspaceSlug?.toString();

  return (
    <div className="mx-auto flex w-full max-w-md flex-col gap-1 rounded-md border border-subtle bg-layer-1 p-4">
      <h2 className="text-14 font-medium text-primary">{title}</h2>
      <p className="text-13 text-tertiary">{description}</p>
      {(action || (withProjectsLink && slug)) && (
        <div className="flex flex-wrap gap-x-4 gap-y-1 pt-2">
          {action && (
            <Link href={action.href} className={LINK_CLASS}>
              {action.label}
            </Link>
          )}
          {withProjectsLink && slug && (
            <Link href={getAppRailApp("projects").getHref(slug)} className={LINK_CLASS}>
              {t("app_rail.open_projects")}
            </Link>
          )}
        </div>
      )}
    </div>
  );
}
