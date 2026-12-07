/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { ReactNode } from "react";
import { ControlLink } from "@plane/blocks/layout";
import { useAppRouter } from "@/hooks/use-app-router";

/** A link inside Lite: a click navigates in place; Ctrl or Cmd and click opens a new tab */
export function LiteDetailLink(props: { href: string; className?: string; children: ReactNode }) {
  const { href, className, children } = props;
  const router = useAppRouter();
  return (
    <ControlLink href={href} onClick={() => router.push(href)} className={className}>
      {children}
    </ControlLink>
  );
}
