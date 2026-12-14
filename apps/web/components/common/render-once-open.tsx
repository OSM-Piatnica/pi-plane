/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { ReactNode } from "react";
import { Suspense, useState } from "react";

type TRenderOnceOpenProps = {
  isOpen: boolean;
  children: ReactNode;
};

/**
 * Renders its children, wrapped in Suspense, from the first time `isOpen` is true and keeps them mounted after
 * that. Pair it with `React.lazy` children: the chunk of a modal is then fetched when the modal is first opened
 * instead of with the page, and a modal that has been opened keeps its state and its closing transition.
 */
export function RenderOnceOpen(props: TRenderOnceOpenProps) {
  const { isOpen, children } = props;
  const [hasOpened, setHasOpened] = useState(isOpen);
  if (isOpen && !hasOpened) setHasOpened(true);
  if (!hasOpened) return null;
  return <Suspense fallback={null}>{children}</Suspense>;
}
