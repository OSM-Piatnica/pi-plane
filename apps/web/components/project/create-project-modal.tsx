/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * Modified by Okręgowa Spółdzielnia Mleczarska w Piątnicy in 2026.
 * See the LICENSE file for details.
 */

import { useState } from "react";
import { useTranslation } from "@plane/i18n";
import { Dialog, DialogContent } from "@makeplane/propel/components/dialog";
import { ScrollArea } from "@makeplane/propel/components/scroll-area";
import { setToast } from "@plane/blocks/toast";
import { getAssetIdFromUrl, checkURLValidity } from "@plane/utils";
// plane ui
// helpers
// plane web components
import { CreateProjectForm } from "@/components/projects/create/root";
import type { TProject } from "@plane/types";
// hooks
import { useProject } from "@/hooks/store/use-project";
// services
import { FileService } from "@/services/file.service";
const fileService = new FileService();

type Props = {
  isOpen: boolean;
  onClose: () => void;
  setToFavorite?: boolean;
  workspaceSlug: string;
  data?: Partial<TProject>;
  templateId?: string;
};

export function CreateProjectModal(props: Props) {
  const { isOpen, onClose, setToFavorite = false, workspaceSlug, data, templateId } = props;
  // hooks
  const { t } = useTranslation();
  const { getProjectById } = useProject();
  // states
  const [prevIsOpen, setPrevIsOpen] = useState(isOpen);
  // whether the create form holds anything the user entered; an outside click then no longer closes the dialog
  const [hasFormInput, setHasFormInput] = useState(false);

  // restart the flow each time the modal opens (adjusted during render)
  if (prevIsOpen !== isOpen) {
    setPrevIsOpen(isOpen);
    if (isOpen) {
      setHasFormInput(false);
    }
  }

  // The create form already asks for every feature, so the dialog ends here: a toast confirms and links the project.
  const handleProjectCreated = (projectId: string) => {
    if (!projectId) return;
    setToast({
      type: "success",
      title: t("congrats"),
      message: t("project_create.created", { name: getProjectById(projectId)?.name ?? "" }),
      actionItems: [
        { label: t("open_project"), href: `/${workspaceSlug}/projects/${projectId}/issues`, primary: true },
      ],
    });
    onClose();
  };

  const handleCoverImageStatusUpdate = async (projectId: string, coverImage: string) => {
    if (!checkURLValidity(coverImage)) {
      await fileService.updateBulkProjectAssetsUploadStatus(workspaceSlug, projectId, projectId, {
        asset_ids: [getAssetIdFromUrl(coverImage)],
      });
    }
  };

  return (
    <Dialog
      open={isOpen}
      // an outside click closes the empty create form, but never discards input
      disablePointerDismissal={hasFormInput}
      onOpenChange={(open) => {
        if (!open) onClose();
      }}
    >
      <DialogContent size="lg">
        {/* CreateProjectForm has no DialogBody scroller of its own yet, so this wrapper keeps the whole form
            (including the submit footer) reachable on short viewports. The bar stays visible, as the app hides
            native scrollbars and the form would otherwise scroll with no cue. */}
        <ScrollArea orientation="vertical" visibility="always">
          <CreateProjectForm
            setToFavorite={setToFavorite}
            workspaceSlug={workspaceSlug}
            onClose={onClose}
            updateCoverImageStatus={handleCoverImageStatusUpdate}
            handleNextStep={handleProjectCreated}
            data={data}
            templateId={templateId}
            onInputChange={setHasFormInput}
          />
        </ScrollArea>
      </DialogContent>
    </Dialog>
  );
}
