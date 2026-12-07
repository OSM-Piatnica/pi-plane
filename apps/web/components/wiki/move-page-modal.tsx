/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogHeading,
  DialogMain,
  DialogTitle,
} from "@makeplane/propel/components/dialog";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { cn, getPageName, getWikiMoveTargets } from "@plane/utils";
import type { TWorkspacePage } from "@/store/pages/workspace-page";
import { useWikiPages } from "./hooks";

type Props = {
  page: TWorkspacePage;
  isOpen: boolean;
  onClose: () => void;
};

const OPTION_CLASS =
  "flex w-full items-center rounded-md px-2 py-1.5 text-left text-13 text-secondary hover:bg-layer-transparent-hover";

/** Puts a page under another page, or at the top: a list of the pages where it fits */
export const MovePageModal = observer(function MovePageModal({ page, isOpen, onClose }: Props) {
  const { t } = useTranslation();
  const { data } = useWikiPages();
  const pages = Object.values(data).filter(
    (candidate): candidate is typeof candidate & { id: string } => !!candidate.id && !candidate.archived_at
  );
  const targets = page.id ? getWikiMoveTargets(pages, page.id) : [];

  const moveTo = async (parentId: string | null) => {
    try {
      await page.moveTo(parentId);
      setToast({ type: "success", title: t("toast.success"), message: t("wiki_app.moved") });
      onClose();
    } catch {
      setToast({ type: "error", title: t("toast.error"), message: t("wiki_app.move_failed") });
    }
  };

  return (
    <Dialog open={isOpen} onOpenChange={(open) => !open && onClose()}>
      <DialogContent size="md">
        <DialogMain>
          <DialogHeader>
            <DialogHeading>
              <DialogTitle>{t("wiki_app.move")}</DialogTitle>
            </DialogHeading>
          </DialogHeader>
          <p className="pb-2 text-13 text-tertiary">{t("wiki_app.move_description")}</p>
          <div className="flex max-h-80 flex-col gap-0.5 overflow-y-auto">
            <button
              type="button"
              className={cn(OPTION_CLASS, !page.parent && "font-medium")}
              onClick={() => moveTo(null)}
            >
              {t("wiki_app.move_to_top")}
            </button>
            {targets.map((row) => (
              <button
                key={row.page.id}
                type="button"
                className={cn(OPTION_CLASS, page.parent === row.page.id && "font-medium")}
                style={{ paddingLeft: 8 + (row.depth - 1) * 12 }}
                onClick={() => moveTo(row.page.id)}
              >
                <span className="truncate">{getPageName(row.page.name)}</span>
              </button>
            ))}
          </div>
        </DialogMain>
      </DialogContent>
    </Dialog>
  );
});
