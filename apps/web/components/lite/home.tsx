/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { isLiteHomeEmpty } from "@/helpers/lite";
import type { TLiteHomeSection } from "@/helpers/lite";
import { useLite } from "@/hooks/store/use-lite";
import { FocusIssueRow } from "./focus-issue-row";

function LiteHomeSection(props: { workspaceSlug: string; section: TLiteHomeSection }) {
  const { workspaceSlug, section } = props;
  const { t } = useTranslation();
  const headingId = `lite-home-${section.key}`;
  return (
    <section aria-labelledby={headingId} className="flex flex-col gap-2">
      <h2 id={headingId} className="flex items-center gap-2 text-14 font-semibold text-primary">
        {t(`lite.home.sections.${section.key}.title`)}
        <span className="rounded-sm bg-layer-2 px-1.5 text-12 font-medium text-tertiary">{section.count}</span>
      </h2>
      {section.rows.length === 0 ? (
        <p className="text-13 text-tertiary">{t(`lite.home.sections.${section.key}.empty`)}</p>
      ) : (
        <ul className="overflow-hidden rounded-md border border-subtle bg-surface-1">
          {section.rows.map((row) => (
            <FocusIssueRow key={row.issue.id} workspaceSlug={workspaceSlug} sectionKey={section.key} row={row} />
          ))}
        </ul>
      )}
      {section.isTruncated && (
        <p className="text-12 text-tertiary">{t("lite.home.truncated", { shown: section.rows.length })}</p>
      )}
    </section>
  );
}

/** "Today and next": the focus lists of the person as plain sections (`docs/lite.md`) */
export const LiteHome = observer(function LiteHome(props: { workspaceSlug: string; hasError: boolean }) {
  const { workspaceSlug, hasError } = props;
  const { t } = useTranslation();
  const { focus, homeSections } = useLite();

  if (!focus) {
    if (hasError) return <p className="p-6 text-13 text-danger-primary">{t("lite.home.load_error")}</p>;
    return (
      <Loader className="flex flex-col gap-4 p-4 md:p-6">
        <Loader.Item height="24px" width="160px" />
        <Loader.Item height="48px" />
        <Loader.Item height="48px" />
        <Loader.Item height="24px" width="160px" />
        <Loader.Item height="48px" />
      </Loader>
    );
  }

  return (
    <div className="mx-auto flex w-full max-w-4xl flex-col gap-6 p-4 md:p-6">
      {isLiteHomeEmpty(homeSections) && (
        <div className="rounded-md border border-subtle bg-layer-1 p-4">
          <p className="text-14 font-medium text-primary">{t("lite.home.empty.title")}</p>
          <p className="text-13 text-tertiary">{t("lite.home.empty.description")}</p>
        </div>
      )}
      {homeSections.map((section) => (
        <LiteHomeSection key={section.key} workspaceSlug={workspaceSlug} section={section} />
      ))}
    </div>
  );
});
