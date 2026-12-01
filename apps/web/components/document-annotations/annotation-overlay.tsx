/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useRef, useState } from "react";
import type { PointerEvent as ReactPointerEvent } from "react";
import { useTranslation } from "@plane/i18n";
import type { TDocumentAnnotation } from "@plane/types";
import { cn, isAreaLargeEnough, normalizedPoint, rectangle } from "@plane/utils";
import type { TRelativePoint, TRelativeRect } from "@plane/utils";
import type { TRenderedPage } from "@/components/document-viewer/types";
import { isResolved } from "./helpers";
import type { TAnnotationDraft, TAnnotationTool } from "./types";

type TAnnotationOverlayProps = {
  page: TRenderedPage;
  /** The remarks of this page (not replies). */
  remarks: TDocumentAnnotation[];
  /** "view" when browsing (and always when read-only): markers only, nothing is drawn. */
  tool: TAnnotationTool;
  /** The remark being written, drawn as a dashed marker. */
  draft?: TAnnotationDraft;
  selectedId?: string;
  /** Without it the markers are not buttons: compare panels and older versions are read-only. */
  onSelect?: (annotation: TDocumentAnnotation) => void;
  onDraw?: (draft: TAnnotationDraft) => void;
};

const PIN_SIZE = 24;

const markerClass = (resolved: boolean, selected: boolean) =>
  cn("absolute", resolved ? "opacity-50" : "opacity-100", selected && "ring-2 ring-accent-strong ring-offset-1");

function Pin(props: { x: number; y: number; page: TRenderedPage; className: string; dashed?: boolean }) {
  const { x, y, page, className, dashed } = props;
  return (
    <span
      aria-hidden="true"
      className={cn(
        "pointer-events-none absolute flex items-center justify-center rounded-full border-2 border-white bg-[#CF603C] shadow-raised-100",
        dashed && "border-dashed",
        className
      )}
      style={{
        left: x * page.width - PIN_SIZE / 2,
        top: y * page.height - PIN_SIZE / 2,
        width: PIN_SIZE,
        height: PIN_SIZE,
      }}
    />
  );
}

const areaStyle = (rect: TRelativeRect, page: TRenderedPage) => ({
  left: rect.x * page.width,
  top: rect.y * page.height,
  width: rect.w * page.width,
  height: rect.h * page.height,
});

/**
 * The remarks of one page over the rendered page: pins as round markers and areas as amber boxes, placed by relative
 * coordinates so they follow zoom. With a drawing tool, a click places a pin and a drag marks an area.
 */
export function AnnotationOverlay(props: TAnnotationOverlayProps) {
  const { page, remarks, tool, draft, selectedId, onSelect, onDraw } = props;
  const { t } = useTranslation();
  const layer = useRef<HTMLDivElement>(null);
  // where a drag began; only the handlers read it
  const start = useRef<TRelativePoint | undefined>(undefined);
  const [dragged, setDragged] = useState<TRelativeRect | undefined>(undefined);
  const drawing = tool !== "view" && Boolean(onDraw);

  const pointAt = (event: ReactPointerEvent<HTMLDivElement>): TRelativePoint | undefined => {
    const box = layer.current?.getBoundingClientRect();
    return box ? normalizedPoint(box, event.clientX, event.clientY) : undefined;
  };

  const onPointerDown = (event: ReactPointerEvent<HTMLDivElement>) => {
    if (!drawing || event.button !== 0 || event.target !== event.currentTarget) return;
    const point = pointAt(event);
    if (!point) return;
    event.currentTarget.setPointerCapture(event.pointerId);
    start.current = point;
    setDragged(tool === "rect" ? { ...point, w: 0, h: 0 } : undefined);
  };

  const onPointerMove = (event: ReactPointerEvent<HTMLDivElement>) => {
    if (!start.current || tool !== "rect") return;
    const point = pointAt(event);
    if (point) setDragged(rectangle(start.current, point));
  };

  const finish = (event: ReactPointerEvent<HTMLDivElement>) => {
    const begin = start.current;
    if (!begin || !onDraw) return;
    const end = pointAt(event) ?? begin;
    start.current = undefined;
    setDragged(undefined);
    if (tool === "pin") {
      onDraw({ mode: "new", kind: "pin", page: page.page, x: end.x, y: end.y });
      return;
    }
    const rect = rectangle(begin, end);
    if (isAreaLargeEnough(rect)) onDraw({ mode: "new", kind: "rect", page: page.page, ...rect });
  };

  const cancel = () => {
    start.current = undefined;
    setDragged(undefined);
  };

  const draftShape = draft?.mode === "new" && draft.page === page.page ? draft : undefined;

  return (
    // The layer only takes pointer input while a drawing tool is chosen; markers are buttons of their own.
    <div
      ref={layer}
      className={cn("absolute inset-0", drawing ? "cursor-crosshair touch-none" : "pointer-events-none")}
      onPointerDown={onPointerDown}
      onPointerMove={onPointerMove}
      onPointerUp={finish}
      onPointerCancel={cancel}
    >
      {remarks
        .filter((remark) => remark.kind === "pin" || remark.kind === "rect")
        .map((remark) => {
          const resolved = isResolved(remark);
          const label = t("document_annotations.marker_label", { author: remark.author_name, body: remark.body });
          const style =
            remark.kind === "rect"
              ? areaStyle(remark, page)
              : {
                  left: remark.x * page.width - PIN_SIZE / 2,
                  top: remark.y * page.height - PIN_SIZE / 2,
                  width: PIN_SIZE,
                  height: PIN_SIZE,
                };
          const shape =
            remark.kind === "rect"
              ? "border-2 border-[#E1A821] bg-[#FFE13C]/25"
              : "rounded-full border-2 border-white bg-[#CF603C] shadow-raised-100";
          const className = cn(
            markerClass(resolved, remark.id === selectedId),
            shape,
            !drawing && "pointer-events-auto"
          );
          return onSelect && !drawing ? (
            <button
              key={remark.id}
              type="button"
              title={label}
              aria-label={label}
              className={className}
              style={style}
              onClick={() => onSelect(remark)}
            />
          ) : (
            <span key={remark.id} title={label} className={cn(className, "pointer-events-none")} style={style} />
          );
        })}
      {dragged && (
        <span
          aria-hidden="true"
          className="pointer-events-none absolute border-2 border-dashed border-[#E1A821] bg-[#FFE13C]/25"
          style={areaStyle(dragged, page)}
        />
      )}
      {draftShape?.kind === "pin" && <Pin x={draftShape.x} y={draftShape.y} page={page} className="" dashed />}
      {draftShape?.kind === "rect" && (
        <span
          aria-hidden="true"
          className="pointer-events-none absolute border-2 border-dashed border-[#E1A821] bg-[#FFE13C]/25"
          style={areaStyle(draftShape, page)}
        />
      )}
    </div>
  );
}
