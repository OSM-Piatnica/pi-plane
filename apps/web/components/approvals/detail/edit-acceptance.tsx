/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { Button } from "@makeplane/propel/components/button";
import { useTranslation } from "@plane/i18n";
import type { TIssue } from "@plane/types";
import { CreateUpdateIssueModal } from "@/components/issues/issue-modal/modal";

type TProps = {
  /** The work item of the acceptance, which the modal edits */
  issue: TIssue | undefined;
  isOpen: boolean;
  onOpen: () => void;
  onClose: () => void;
  /** Called after the work item is saved: the screen reloads the acceptance */
  onSaved: () => void;
};

/**
 * "Edit" in the header of the acceptance screen: the same modal that starts an acceptance, opened on its work item,
 * for the title, the owners (assignees), the due date and the other properties. The project and the type stay put.
 */
export function EditAcceptance(props: TProps) {
  const { issue, isOpen, onOpen, onClose, onSaved } = props;
  const { t } = useTranslation();
  if (!issue) return null;
  return (
    <>
      <Button variant="secondary" size="md" stretch="auto" label={t("edit")} onClick={onOpen} />
      <CreateUpdateIssueModal
        isOpen={isOpen}
        onClose={onClose}
        data={issue}
        withDraftIssueWrapper={false}
        isProjectSelectionDisabled
        onSubmit={async () => onSaved()}
      />
    </>
  );
}
