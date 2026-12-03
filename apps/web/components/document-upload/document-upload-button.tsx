/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useRef, useState } from "react";
import { isCancel } from "axios";
// plane imports
import { Button } from "@makeplane/propel/components/button";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import type { TDocumentUploadResult } from "@plane/types";
// helpers
import { getApprovalErrorMessage } from "@/helpers/approval-error";
import type { TDocumentUploadProgress, TDocumentUploadTargetRef } from "@/helpers/document-upload";
import { getUploadPercent, uploadDocumentFile } from "@/helpers/document-upload";
// services
import { DocumentService } from "@/services/document/document.service";

const documentService = new DocumentService();

type TProps = {
  workspaceSlug: string;
  projectId: string;
  /** A new document of a work item, or a new version of a document. */
  target: TDocumentUploadTargetRef;
  label: string;
  disabled?: boolean;
  /** The file types the picker offers, as for `<input accept>`. */
  accept?: string;
  variant?: "primary" | "secondary";
  /**
   * Called with the document and the version the upload recorded. It may reject (a toast has been shown by the caller);
   * the button then only ends the upload.
   */
  onUploaded: (result: TDocumentUploadResult) => Promise<void> | void;
};

/**
 * A button that picks a file and uploads it to the document store as a new document or a new version (B3). It shows the
 * share done while it works, and says what went wrong in the person's language. See `helpers/document-upload.ts` for
 * what happens to the bytes in the native store and in SharePoint.
 */
export function DocumentUploadButton(props: TProps) {
  const { workspaceSlug, projectId, target, label, disabled, accept, variant = "secondary", onUploaded } = props;
  const { t } = useTranslation();
  const inputRef = useRef<HTMLInputElement>(null);
  const [progress, setProgress] = useState<TDocumentUploadProgress | undefined>(undefined);
  const [isWorking, setIsWorking] = useState(false);

  const handleFile = async (file: File) => {
    setIsWorking(true);
    setProgress(undefined);
    try {
      const result = await uploadDocumentFile({
        api: documentService,
        workspaceSlug,
        projectId,
        file,
        target,
        onProgress: setProgress,
      });
      await onUploaded(result);
    } catch (error) {
      // `onUploaded` reports its own failures and does not throw
      if (!isCancel(error)) {
        setToast({
          type: "error",
          title: t("toast.error"),
          message: getApprovalErrorMessage(error, t("document_upload.failed"), t),
        });
      }
    } finally {
      setIsWorking(false);
      setProgress(undefined);
    }
  };

  const percent = getUploadPercent(progress);
  let busyLabel = t("document_upload.uploading", { percent });
  if (progress?.phase === "hashing") busyLabel = t("document_upload.checking", { percent });
  if (progress?.phase === "finishing" || (isWorking && !progress)) busyLabel = t("document_upload.finishing");

  return (
    <>
      <input
        ref={inputRef}
        type="file"
        className="hidden"
        accept={accept}
        data-testid="document-upload-input"
        onChange={(event) => {
          const file = event.target.files?.[0];
          // the same file can be picked again after a failure
          event.target.value = "";
          if (file) void handleFile(file);
        }}
      />
      <Button
        variant={variant}
        size="md"
        stretch="auto"
        label={isWorking ? busyLabel : label}
        loading={isWorking}
        disabled={disabled || isWorking}
        onClick={() => inputRef.current?.click()}
      />
    </>
  );
}
