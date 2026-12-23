/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import { StepsColumn } from "@/components/approvals/detail/screen-columns";

const section = vi.hoisted(() => vi.fn((_props: Record<string, unknown>) => null));

vi.mock("@/components/acceptance/correction-answers-section", () => ({ CorrectionAnswersSection: section }));
vi.mock("@/components/acceptance/acceptance-history", () => ({ AcceptanceHistory: () => null }));
vi.mock("@/components/acceptance/acceptance-panel-parts", () => ({
  AcceptanceActionBar: () => null,
  AcceptanceHeader: () => null,
  AcceptanceStepsSection: () => null,
  AcceptanceVersionsSection: () => null,
  ApprovalBanner: () => null,
}));
vi.mock("@/components/document-annotations", () => ({ DocumentVersionPane: () => null }));
vi.mock("@makeplane/propel/components/tabs", () => ({
  Tab: () => null,
  Tabs: (props: { children: unknown }) => props.children,
  TabsList: () => null,
  TabsPanel: (props: { children: unknown }) => props.children,
}));
vi.mock("@plane/i18n", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));

const render = (canConfigure: boolean, isViewingOlder: boolean) => {
  section.mockClear();
  const approval = { can_configure: canConfigure, status: "in_approval", steps: [] };
  const screen = {
    controls: {},
    versions: { shownNumber: 2, revision: "r", isViewingOlder },
    actions: {},
    dialogs: {},
    stepRows: [],
  };
  renderToStaticMarkup(
    createElement(StepsColumn, {
      screen,
      approval,
      workspaceSlug: "osm",
      projectId: "p",
      issueId: "i",
    } as unknown as Parameters<typeof StepsColumn>[0])
  );
  return section.mock.calls[0]?.[0];
};

describe("the full-screen approval page", () => {
  it("shows the corrections asked for on the version before, to be answered", () => {
    expect(render(true, false)).toMatchObject({ issueId: "i", shownNumber: 2, revision: "r", canAnswer: true });
  });

  it("does not offer to answer on an older version or without the right to", () => {
    expect(render(true, true)).toMatchObject({ canAnswer: false });
    expect(render(false, false)).toMatchObject({ canAnswer: false });
  });
});
