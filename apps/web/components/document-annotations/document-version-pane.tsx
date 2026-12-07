/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { DocumentPane } from "@/components/document-viewer";
import { useVersionAnnotations } from "./use-version-annotations";
import type { TAnnotatedVersion } from "./use-version-annotations";

/**
 * One version of a document in the page itself, not in a dialog (the middle of the Approvals app's Layout / Artwork
 * page): the viewer with the remarks and their tools, as `DocumentVersionViewer` has them. The remarks of an older
 * version are read-only.
 */
export const DocumentVersionPane = observer(function DocumentVersionPane(props: { current: TAnnotatedVersion }) {
  const { source, version } = props.current;
  const annotations = useVersionAnnotations(version, source, true);
  if (!annotations.annotatable) return <DocumentPane key={source.id} source={source} />;
  return (
    <DocumentPane
      key={source.id}
      source={source}
      renderOverlay={annotations.renderOverlay}
      renderFooter={annotations.renderFooter}
    />
  );
});
