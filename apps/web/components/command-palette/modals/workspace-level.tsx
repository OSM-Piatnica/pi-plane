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

// fetched when first opened
const CreateProjectModal = lazy(() =>
  import("@/components/project/create-project-modal").then((module) => ({ default: module.CreateProjectModal }))
);

export type TWorkspaceLevelModalsProps = {
  workspaceSlug: string;
};

export const WorkspaceLevelModals = observer(function WorkspaceLevelModals(props: TWorkspaceLevelModalsProps) {
  const { workspaceSlug } = props;
  // store hooks
  const { isCreateProjectModalOpen, toggleCreateProjectModal } = useCommandPalette();

  return (
    <>
      <RenderOnceOpen isOpen={isCreateProjectModalOpen}>
        <CreateProjectModal
          isOpen={isCreateProjectModalOpen}
          onClose={() => toggleCreateProjectModal(false)}
          workspaceSlug={workspaceSlug.toString()}
        />
      </RenderOnceOpen>
    </>
  );
});
