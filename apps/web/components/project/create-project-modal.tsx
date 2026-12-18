/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * Modified by Okręgowa Spółdzielnia Mleczarska w Piątnicy in 2026.
 * See the LICENSE file for details.
 */

import { useState } from "react";
import { Dialog, DialogContent } from "@makeplane/propel/components/dialog";
import { ScrollArea } from "@makeplane/propel/components/scroll-area";
import { getAssetIdFromUrl, checkURLValidity } from "@plane/utils";
// plane ui
// helpers
// plane web components
import { CreateProjectForm } from "@/components/projects/create/root";
import type { TProject } from "@plane/types";
// services
import { FileService } from "@/services/file.service";
const fileService = new FileService();
import { ProjectFeatureUpdate } from "./project-feature-update";

type Props = {
  isOpen: boolean;
  onClose: () => void;
  setToFavorite?: boolean;
  workspaceSlug: string;
  data?: Partial<TProject>;
  templateId?: string;
};

enum EProjectCreationSteps {
  CREATE_PROJECT = "CREATE_PROJECT",
  FEATURE_SELECTION = "FEATURE_SELECTION",
}

export function CreateProjectModal(props: Props) {
  const { isOpen, onClose, setToFavorite = false, workspaceSlug, data, templateId } = props;
  // states
  const [currentStep, setCurrentStep] = useState<EProjectCreationSteps>(EProjectCreationSteps.CREATE_PROJECT);
  const [createdProjectId, setCreatedProjectId] = useState<string | null>(null);
  const [prevIsOpen, setPrevIsOpen] = useState(isOpen);
  // whether the create form holds anything the user entered; an outside click then no longer closes the dialog
  const [hasFormInput, setHasFormInput] = useState(false);

  // restart the flow each time the modal opens (adjusted during render)
  if (prevIsOpen !== isOpen) {
    setPrevIsOpen(isOpen);
    if (isOpen) {
      setCurrentStep(EProjectCreationSteps.CREATE_PROJECT);
      setCreatedProjectId(null);
      setHasFormInput(false);
    }
  }

  const handleNextStep = (projectId: string) => {
    if (!projectId) return;
    setCreatedProjectId(projectId);
    setCurrentStep(EProjectCreationSteps.FEATURE_SELECTION);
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
      // an outside click closes the empty create form, but never discards input or the feature step
      disablePointerDismissal={currentStep !== EProjectCreationSteps.CREATE_PROJECT || hasFormInput}
      onOpenChange={(open) => {
        if (!open) onClose();
      }}
    >
      <DialogContent size="lg">
        {currentStep === EProjectCreationSteps.CREATE_PROJECT && (
          // CreateProjectForm has no DialogBody scroller of its own yet, so this wrapper keeps the
          // whole form (including the submit footer) reachable on short viewports. The bar stays visible,
          // as the app hides native scrollbars and the form would otherwise scroll with no cue.
          <ScrollArea orientation="vertical" visibility="always">
            <CreateProjectForm
              setToFavorite={setToFavorite}
              workspaceSlug={workspaceSlug}
              onClose={onClose}
              updateCoverImageStatus={handleCoverImageStatusUpdate}
              handleNextStep={handleNextStep}
              data={data}
              templateId={templateId}
              onInputChange={setHasFormInput}
            />
          </ScrollArea>
        )}
        {currentStep === EProjectCreationSteps.FEATURE_SELECTION && (
          <ProjectFeatureUpdate projectId={createdProjectId} workspaceSlug={workspaceSlug} onClose={onClose} />
        )}
      </DialogContent>
    </Dialog>
  );
}
