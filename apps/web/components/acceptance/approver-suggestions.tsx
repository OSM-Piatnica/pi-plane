/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
// plane imports
import { Button } from "@makeplane/propel/components/button";
import { useTranslation } from "@plane/i18n";
import type { TApproverSuggestion } from "@plane/types";
// hooks
import { useMember } from "@/hooks/store/use-member";

type TProps = {
  people: TApproverSuggestion[];
  onPick: (userId: string) => void;
};

/**
 * One-click suggestions next to an approver picker (roadmap step C8a): people of the departments with the RACI role
 * approver on the work item. Picking one only fills the picker; nothing is saved or applied before "Save".
 */
export const ApproverSuggestions = observer(function ApproverSuggestions(props: TProps) {
  const { people, onPick } = props;
  const { t } = useTranslation();
  const { getUserDetails } = useMember();
  if (people.length === 0) return null;
  return (
    <div className="mt-2 flex flex-wrap items-center gap-1.5" data-testid="approver-suggestions">
      <span className="text-12 text-tertiary">{t("approval.editor.suggestions_title")}</span>
      {people.map((person) => {
        const name = getUserDetails(person.id)?.display_name || person.name;
        return (
          <Button
            key={person.id}
            variant="secondary"
            size="sm"
            stretch="auto"
            label={name}
            aria-label={t("approval.editor.suggestion_aria", { name })}
            onClick={() => onPick(person.id)}
          />
        );
      })}
    </div>
  );
});
