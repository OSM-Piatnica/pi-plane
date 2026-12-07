/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

// plane imports
import { NewTabOutline } from "@makeplane/propel/icons";
import { Tooltip } from "@makeplane/propel/components/tooltip";
import { useTranslation } from "@plane/i18n";
import type { IProject } from "@plane/types";
import { getProcedureBadgeVersion, getSafeProcedureUrl } from "@plane/utils";

type Props = {
  project: Pick<IProject, "is_procedure_reference_enabled" | "procedure_version" | "procedure_url"> | undefined;
};

const BADGE_CLASS =
  "group flex flex-shrink-0 items-center gap-1.5 rounded-sm bg-layer-2 px-2.5 py-1 text-11 font-medium text-secondary";

/**
 * The procedure a project follows, in its header: "Procedure 8", a link to the document when there is one. Nothing
 * while the project has procedure references off or has neither a version nor a link.
 */
export function ProcedureBadge(props: Props) {
  const { project } = props;
  const { t } = useTranslation();
  if (!project?.is_procedure_reference_enabled) return null;
  const version = getProcedureBadgeVersion(project.procedure_version);
  const url = getSafeProcedureUrl(project.procedure_url);
  if (!version && !url) return null;

  const label = version
    ? t("procedure_reference.header.version", { version })
    : t("procedure_reference.header.procedure");

  if (!url) return <span className={BADGE_CLASS}>{label}</span>;
  return (
    <Tooltip label={t("procedure_reference.header.open_document")}>
      <a href={url} className={BADGE_CLASS} target="_blank" rel="noopener noreferrer">
        {label}
        <NewTabOutline className="h-3 w-3" />
      </a>
    </Tooltip>
  );
}
