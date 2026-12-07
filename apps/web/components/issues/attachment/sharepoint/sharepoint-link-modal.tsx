/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import { Button } from "@makeplane/propel/components/button";
import {
  Dialog,
  DialogActions,
  DialogBody,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogHeading,
  DialogMain,
  DialogTitle,
} from "@makeplane/propel/components/dialog";
import { useTranslation } from "@plane/i18n";
import type { TDocumentAttachmentLink, TDocumentAttachmentTarget, TIssueAttachment } from "@plane/types";
// helpers
import { getSharePointAttachmentErrorMessage } from "@/helpers/sharepoint-attachment";
// local imports
import { SharePointFileBrowser } from "./sharepoint-file-browser";
import { SharePointUrlForm } from "./sharepoint-url-form";
import { documentAttachmentService } from "./use-sharepoint-target";

type Props = {
  workspaceSlug: string;
  projectId: string;
  issueId: string;
  library: NonNullable<TDocumentAttachmentTarget["library"]>;
  onClose: () => void;
  /** Called with the attachment the API made; the dialog closes after it. */
  onLinked: (attachment: TIssueAttachment) => void;
};

/** "Link SharePoint file": pick a file of the project's library, or paste its address. Nothing is copied. */
export function SharePointLinkModal(props: Props) {
  const { workspaceSlug, projectId, issueId, library, onClose, onLinked } = props;
  const { t } = useTranslation();
  const [mode, setMode] = useState<"browse" | "url">("browse");
  const [isLinking, setIsLinking] = useState(false);
  const [error, setError] = useState("");

  const link = async (data: TDocumentAttachmentLink) => {
    setIsLinking(true);
    setError("");
    try {
      const attachment = await documentAttachmentService.link(workspaceSlug, projectId, issueId, data);
      onLinked(attachment);
      onClose();
    } catch (failure) {
      setError(getSharePointAttachmentErrorMessage(failure, t("sharepoint_attachments.link_error"), t));
      setIsLinking(false);
    }
  };

  return (
    <Dialog
      open
      onOpenChange={(open) => {
        if (!open) onClose();
      }}
    >
      <DialogContent size="lg">
        <DialogMain>
          <DialogHeader>
            <DialogHeading>
              <DialogTitle>{t("sharepoint_attachments.link_title")}</DialogTitle>
              <DialogDescription>
                {t("sharepoint_attachments.link_description", { library: library.name })}
              </DialogDescription>
            </DialogHeading>
          </DialogHeader>
          <DialogBody>
            <div className="flex flex-col gap-3">
              <div className="flex gap-2">
                <Button
                  size="md"
                  stretch="auto"
                  variant={mode === "browse" ? "primary" : "secondary"}
                  label={t("sharepoint_attachments.browse_tab")}
                  onClick={() => setMode("browse")}
                />
                <Button
                  size="md"
                  stretch="auto"
                  variant={mode === "url" ? "primary" : "secondary"}
                  label={t("sharepoint_attachments.url_tab")}
                  onClick={() => setMode("url")}
                />
              </div>
              {mode === "browse" ? (
                <SharePointFileBrowser
                  workspaceSlug={workspaceSlug}
                  projectId={projectId}
                  issueId={issueId}
                  libraryName={library.name}
                  isLinking={isLinking}
                  onPick={(entry) => void link({ path: entry.path })}
                />
              ) : (
                <SharePointUrlForm
                  isLinking={isLinking}
                  isEnabled={library.has_address}
                  onLink={(url) => void link({ url })}
                />
              )}
              {error && (
                <p role="alert" className="text-13 text-danger-primary">
                  {error}
                </p>
              )}
            </div>
          </DialogBody>
          <DialogActions>
            <Button size="md" stretch="auto" variant="secondary" onClick={onClose} label={t("cancel")} />
          </DialogActions>
        </DialogMain>
      </DialogContent>
    </Dialog>
  );
}
