/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { DocumentViewerModal } from "@/components/document-viewer";
import { CompareMarkers, isPdfSource, useVersionAnnotations } from "./use-version-annotations";
import type { TAnnotatedVersion } from "./use-version-annotations";

export type { TAnnotatedVersion } from "./use-version-annotations";

type TDocumentVersionViewerProps = {
  isOpen: boolean;
  onClose: () => void;
  current: TAnnotatedVersion;
  /** Other versions to compare with; their remarks are shown read-only. */
  compareWith?: TAnnotatedVersion[];
};

/**
 * The document viewer for one version of a document from the document store, with its remarks (roadmap step C3):
 * Browse plus three tools (page comment, comment at a point, mark an area), the remarks of the current page under the
 * preview, resolve and reopen, replies, and the XFDF and "PDF with comments" exports. Older versions and compare
 * panels are read-only. Remarks are offered on PDFs only, as in the Studio prototype; other files open in the plain
 * viewer.
 */
export const DocumentVersionViewer = observer(function DocumentVersionViewer(props: TDocumentVersionViewerProps) {
  const { isOpen, onClose, current, compareWith = [] } = props;
  const { source, version } = current;
  const annotations = useVersionAnnotations(version, source, isOpen);

  const compareCandidates = compareWith.map((item) => item.source);
  const compareVersions = new Map(compareWith.map((item) => [item.source.id, item.version]));

  if (!annotations.annotatable)
    return (
      <DocumentViewerModal isOpen={isOpen} onClose={onClose} source={source} compareCandidates={compareCandidates} />
    );

  return (
    <DocumentViewerModal
      isOpen={isOpen}
      onClose={() => {
        annotations.reset();
        onClose();
      }}
      source={source}
      compareCandidates={compareCandidates}
      renderOverlay={annotations.renderOverlay}
      renderCompareOverlay={(other, page) => {
        const otherVersion = compareVersions.get(other.id);
        return otherVersion && isPdfSource(other) ? <CompareMarkers version={otherVersion} page={page} /> : null;
      }}
      renderFooter={annotations.renderFooter}
    />
  );
});
