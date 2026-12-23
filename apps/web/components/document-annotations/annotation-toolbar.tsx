/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useTranslation } from "@plane/i18n";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { Tooltip } from "@makeplane/propel/components/tooltip";
import { ChatOutline, Cursor, DownloadOutline, PinOutline, PlusSquareOutline } from "@makeplane/propel/icons";
import type { TAnnotationExportFormat } from "./export";
import type { TAnnotationTool } from "./types";

type TAnnotationToolbarProps = {
  tool: TAnnotationTool;
  readOnly: boolean;
  exporting: TAnnotationExportFormat | undefined;
  onToolChange: (tool: TAnnotationTool) => void;
  onPageComment: () => void;
  onExport: (format: TAnnotationExportFormat) => void;
};

/** Browse, the three ways to add a remark, and the two exports (also on read-only versions). */
export function AnnotationToolbar(props: TAnnotationToolbarProps) {
  const { tool, readOnly, exporting, onToolChange, onPageComment, onExport } = props;
  const { t } = useTranslation();
  const tools: { value: TAnnotationTool; label: string; icon: typeof Cursor }[] = [
    { value: "view", label: t("document_annotations.browse"), icon: Cursor },
    { value: "pin", label: t("document_annotations.tool_pin"), icon: PinOutline },
    { value: "rect", label: t("document_annotations.tool_rect"), icon: PlusSquareOutline },
  ];

  return (
    <div className="flex flex-wrap items-center gap-2" role="toolbar" aria-label={t("document_annotations.toolbar")}>
      {!readOnly && (
        <>
          {tools.map((item) => (
            <Button
              key={item.value}
              variant={tool === item.value ? "primary" : "secondary"}
              size="sm"
              stretch="auto"
              aria-pressed={tool === item.value}
              icon={<Icon icon={item.icon} />}
              label={item.label}
              onClick={() => onToolChange(item.value)}
            />
          ))}
          <Button
            variant="secondary"
            size="sm"
            stretch="auto"
            icon={<Icon icon={ChatOutline} />}
            label={t("document_annotations.page_comment")}
            onClick={onPageComment}
          />
        </>
      )}
      <span className="flex-1" />
      <Tooltip label={t("document_annotations.export_xfdf_tip")} side="top">
        <span className="inline-flex">
          <Button
            variant="ghost"
            size="sm"
            stretch="auto"
            icon={<Icon icon={DownloadOutline} />}
            label={t("document_annotations.export_xfdf")}
            loading={exporting === "xfdf"}
            disabled={exporting !== undefined}
            onClick={() => onExport("xfdf")}
          />
        </span>
      </Tooltip>
      <Tooltip label={t("document_annotations.export_pdf_tip")} side="top">
        <span className="inline-flex">
          <Button
            variant="ghost"
            size="sm"
            stretch="auto"
            icon={<Icon icon={DownloadOutline} />}
            label={t("document_annotations.export_pdf")}
            loading={exporting === "pdf"}
            disabled={exporting !== undefined}
            onClick={() => onExport("pdf")}
          />
        </span>
      </Tooltip>
    </div>
  );
}
