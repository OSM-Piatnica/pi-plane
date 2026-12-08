/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * Modified by Okręgowa Spółdzielnia Mleczarska w Piątnicy in 2026.
 * See the LICENSE file for details.
 */

import { lazy } from "react";
import { observer } from "mobx-react";
// components
import { RenderOnceOpen } from "@/components/common/render-once-open";
// hooks
import { useCommandPalette } from "@/hooks/store/use-command-palette";
import { EPageStoreType } from "@/hooks/store";

// the modals are fetched when first opened, so the page does not load their code (forms, editor, charts) up front
const CycleCreateUpdateModal = lazy(() =>
  import("@/components/cycles/modal").then((module) => ({ default: module.CycleCreateUpdateModal }))
);
const CreateUpdateModuleModal = lazy(() =>
  import("@/components/modules/modal").then((module) => ({ default: module.CreateUpdateModuleModal }))
);
const CreatePageModal = lazy(() =>
  import("@/components/pages/modals/create-page-modal").then((module) => ({ default: module.CreatePageModal }))
);
const CreateUpdateProjectViewModal = lazy(() =>
  import("@/components/views/modal").then((module) => ({ default: module.CreateUpdateProjectViewModal }))
);

export type TProjectLevelModalsProps = {
  workspaceSlug: string;
  projectId: string;
};

export const ProjectLevelModals = observer(function ProjectLevelModals(props: TProjectLevelModalsProps) {
  const { workspaceSlug, projectId } = props;
  // store hooks
  const {
    isCreateCycleModalOpen,
    toggleCreateCycleModal,
    isCreateModuleModalOpen,
    toggleCreateModuleModal,
    isCreateViewModalOpen,
    toggleCreateViewModal,
    createPageModal,
    toggleCreatePageModal,
  } = useCommandPalette();

  return (
    <>
      <RenderOnceOpen isOpen={isCreateCycleModalOpen}>
        <CycleCreateUpdateModal
          isOpen={isCreateCycleModalOpen}
          handleClose={() => toggleCreateCycleModal(false)}
          workspaceSlug={workspaceSlug.toString()}
          projectId={projectId.toString()}
        />
      </RenderOnceOpen>
      <RenderOnceOpen isOpen={isCreateModuleModalOpen}>
        <CreateUpdateModuleModal
          isOpen={isCreateModuleModalOpen}
          onClose={() => toggleCreateModuleModal(false)}
          workspaceSlug={workspaceSlug.toString()}
          projectId={projectId.toString()}
        />
      </RenderOnceOpen>
      <RenderOnceOpen isOpen={isCreateViewModalOpen}>
        <CreateUpdateProjectViewModal
          isOpen={isCreateViewModalOpen}
          onClose={() => toggleCreateViewModal(false)}
          workspaceSlug={workspaceSlug.toString()}
          projectId={projectId.toString()}
        />
      </RenderOnceOpen>
      <RenderOnceOpen isOpen={createPageModal.isOpen}>
        <CreatePageModal
          workspaceSlug={workspaceSlug.toString()}
          projectId={projectId.toString()}
          isModalOpen={createPageModal.isOpen}
          pageAccess={createPageModal.pageAccess}
          handleModalClose={() => toggleCreatePageModal({ isOpen: false })}
          redirectionEnabled
          storeType={EPageStoreType.PROJECT}
        />
      </RenderOnceOpen>
    </>
  );
});
