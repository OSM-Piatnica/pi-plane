/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
// plane imports
import { Tooltip } from "@makeplane/propel/components/tooltip";
import { useTranslation } from "@plane/i18n";
// hooks
import { useProject } from "@/hooks/store/use-project";
import { useProcedureReferences } from "@/hooks/use-procedure-references";

type Props = {
  workspaceSlug: string | undefined;
  projectId: string | null | undefined;
  issueId: string;
};

/**
 * The form a work item is done on ("Form" property of procedure references), as a chip next to its name in list
 * and timeline rows; the tooltip adds the procedure step. Nothing while the project has the feature off or the work
 * item names no form.
 */
export const ProcedureFormChip = observer(function ProcedureFormChip(props: Props) {
  const { workspaceSlug, projectId, issueId } = props;
  // store hooks
  const { getProjectById } = useProject();
  const { t } = useTranslation();
  // derived values
  const enabled = Boolean(projectId && getProjectById(projectId)?.is_procedure_reference_enabled);
  const { references } = useProcedureReferences(workspaceSlug, projectId ?? undefined, enabled);
  const reference = enabled ? references[issueId] : undefined;
  if (!reference?.form_ref) return null;

  const label = reference.procedure_ref
    ? `${t("procedure_reference.form_ref")}: ${reference.form_ref} · ${t("procedure_reference.procedure_ref")}: ${reference.procedure_ref}`
    : `${t("procedure_reference.form_ref")}: ${reference.form_ref}`;

  return (
    <Tooltip label={label}>
      <span className="ml-1.5 inline-flex h-5 max-w-32 flex-shrink-0 items-center truncate rounded-sm border border-subtle bg-layer-1 px-1.5 text-11 font-medium text-secondary">
        {reference.form_ref}
      </span>
    </Tooltip>
  );
});
