/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { ReactNode } from "react";
import { Tooltip } from "@makeplane/propel/components/tooltip";

type TProps = {
  /** What the control does, or why it cannot be used now. */
  label: string;
  children: ReactNode;
};

/** A tooltip around a control. The span keeps it working on disabled buttons, which swallow pointer events. */
export function Tip(props: TProps) {
  const { label, children } = props;
  return (
    <Tooltip label={label} side="top">
      <span className="inline-flex">{children}</span>
    </Tooltip>
  );
}
