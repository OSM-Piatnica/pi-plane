/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { useTranslation } from "@plane/i18n";
import { useIssueModal } from "@/hooks/context/use-issue-modal";

/** The approver of each step of the acceptance a template starts: one person of the step's group. */
export const TemplateApprovers = observer(function TemplateApprovers() {
  const { t } = useTranslation();
  const { approvalWorkflow, approvalApprovers, setApprovalApprover } = useIssueModal();
  if (approvalWorkflow.length === 0) return null;

  return (
    <div className="space-y-1.5" data-testid="template-approvers">
      <p className="text-12 font-medium text-secondary">{t("work_item_templates.approvers_title")}</p>
      {approvalWorkflow.map((step) => (
        <label key={step.key} className="flex flex-wrap items-center gap-2 text-13 text-primary">
          <span className="min-w-0 flex-1 truncate">
            {t("work_item_templates.approver_for_step", { step: step.name, group: step.approver_group_name })}
          </span>
          <select
            value={approvalApprovers[step.key] ?? ""}
            onChange={(event) => setApprovalApprover(step.key, event.target.value)}
            className="h-7 rounded-md border border-subtle bg-surface-1 px-1.5 text-13 text-primary"
          >
            <option value="">{t("work_item_templates.approver_placeholder")}</option>
            {step.candidates.map((person) => (
              <option key={person.id} value={person.id}>
                {person.display_name}
              </option>
            ))}
          </select>
        </label>
      ))}
    </div>
  );
});
