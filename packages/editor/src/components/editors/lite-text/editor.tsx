/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * Modified by Okręgowa Spółdzielnia Mleczarska w Piątnicy in 2026.
 * See the LICENSE file for details.
 */

import { forwardRef, useEffect, useMemo, useRef } from "react";
// components
import { EditorWrapper } from "@/components/editors/editor-wrapper";
// extensions
import { EnterKeyExtension } from "@/extensions";
// types
import type { EditorRefApi, ILiteTextEditorProps } from "@/types";

const EMPTY_EXTENSIONS: NonNullable<ILiteTextEditorProps["extensions"]> = [];

function LiteTextEditor(props: ILiteTextEditorProps) {
  const {
    onEnterKeyPress,
    submitShortcut = "enter",
    disabledExtensions,
    extensions: externalExtensions = EMPTY_EXTENSIONS,
  } = props;
  // refs
  const submitShortcutRef = useRef(submitShortcut);

  useEffect(() => {
    submitShortcutRef.current = submitShortcut;
  }, [submitShortcut]);

  const extensions = useMemo(() => {
    const resolvedExtensions = [...externalExtensions];

    if (!disabledExtensions?.includes("enter-key")) {
      resolvedExtensions.push(
        EnterKeyExtension({ onEnterKeyPress, getSubmitShortcut: () => submitShortcutRef.current })
      );
    }

    return resolvedExtensions;
  }, [externalExtensions, disabledExtensions, onEnterKeyPress]);

  return <EditorWrapper {...props} extensions={extensions} />;
}

const LiteTextEditorWithRef = forwardRef(function LiteTextEditorWithRef(
  props: ILiteTextEditorProps,
  ref: React.ForwardedRef<EditorRefApi>
) {
  return <LiteTextEditor {...props} forwardedRef={ref as React.MutableRefObject<EditorRefApi | null>} />;
});

LiteTextEditorWithRef.displayName = "LiteTextEditorWithRef";

export { LiteTextEditorWithRef };
