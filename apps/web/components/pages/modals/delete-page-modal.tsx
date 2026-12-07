/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * Modified by Okręgowa Spółdzielnia Mleczarska w Piątnicy in 2026.
 * See the LICENSE file for details.
 */

import { useState } from "react";
import { observer } from "mobx-react";
// ui
import { useParams } from "next/navigation";
import { useTranslation } from "@plane/i18n";
import { setToast } from "@plane/blocks/toast";
import { ConfirmDialog } from "@plane/blocks/dialog";
import { getPageName } from "@plane/utils";
// constants
import { useAppRouter } from "@/hooks/use-app-router";
import { EPageStoreType, usePageStore } from "@/hooks/store";
// store
import type { TPageInstance } from "@/store/pages/base-page";

type TConfirmPageDeletionProps = {
  isOpen: boolean;
  onClose: () => void;
  page: TPageInstance;
  storeType: EPageStoreType;
};

export const DeletePageModal = observer(function DeletePageModal(props: TConfirmPageDeletionProps) {
  const { isOpen, onClose, page, storeType } = props;
  // translation
  const { t } = useTranslation();
  // states
  const [isDeleting, setIsDeleting] = useState(false);
  // store hooks
  const { removePage } = usePageStore(storeType);

  // derived values
  const { id: pageId, name } = page;

  const handleClose = () => {
    setIsDeleting(false);
    onClose();
  };

  const router = useAppRouter();
  const { pageId: routePageId, workspaceSlug } = useParams();

  const handleDelete = async () => {
    if (!pageId) return;
    setIsDeleting(true);
    try {
      await removePage({ pageId });
      handleClose();
      setToast({
        type: "success",
        title: t("toast.success"),
        message: t("page_ui.delete_modal.success"),
      });

      if (routePageId) {
        // a deleted workspace page is left for the wiki start: "back" may lead to a page of another app or nowhere
        if (storeType === EPageStoreType.WORKSPACE && workspaceSlug) router.push(`/${workspaceSlug}/wiki`);
        else router.back();
      }
    } catch {
      setToast({
        type: "error",
        title: t("toast.error"),
        message: t("page_ui.delete_modal.error"),
      });
    } finally {
      setIsDeleting(false);
    }
  };

  if (!page || !page.id) return null;

  return (
    <ConfirmDialog
      handleClose={handleClose}
      handleSubmit={handleDelete}
      isSubmitting={isDeleting}
      isOpen={isOpen}
      title={t("page_ui.delete_modal.title")}
      content={
        <>
          {t("page_ui.delete_modal.content_prefix")}{" "}
          <span className="font-medium break-words break-all text-primary">{getPageName(name)}</span>
          {t("page_ui.delete_modal.content_suffix")}
        </>
      }
    />
  );
});
