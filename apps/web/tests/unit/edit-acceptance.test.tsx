/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import type { TIssue } from "@plane/types";

const modalProps = vi.fn();

vi.mock("@plane/i18n", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
vi.mock("@/components/issues/issue-modal/modal", () => ({
  CreateUpdateIssueModal: (props: Record<string, unknown>) => {
    modalProps(props);
    return <div data-testid="issue-modal" />;
  },
}));

const { EditAcceptance } = await import("../../components/approvals/detail/edit-acceptance");

const issue = { id: "issue-1", project_id: "project-1", name: "A1" } as TIssue;
const noop = () => undefined;

describe("EditAcceptance", () => {
  it("shows nothing until the work item of the acceptance is loaded", () => {
    const html = renderToStaticMarkup(
      <EditAcceptance issue={undefined} isOpen={false} onOpen={noop} onClose={noop} onSaved={noop} />
    );
    expect(html).toBe("");
  });

  it("shows the Edit button and opens the modal on the work item with its project locked", () => {
    modalProps.mockClear();
    const html = renderToStaticMarkup(
      <EditAcceptance issue={issue} isOpen onOpen={noop} onClose={noop} onSaved={noop} />
    );
    expect(html).toContain("edit");
    expect(modalProps).toHaveBeenCalledWith(
      expect.objectContaining({ isOpen: true, data: issue, isProjectSelectionDisabled: true })
    );
    expect(modalProps.mock.calls[0]?.[0]).not.toHaveProperty("startAsAcceptance");
  });

  it("reloads the acceptance after the work item is saved", async () => {
    modalProps.mockClear();
    const onSaved = vi.fn();
    renderToStaticMarkup(<EditAcceptance issue={issue} isOpen onOpen={noop} onClose={noop} onSaved={onSaved} />);
    const props = modalProps.mock.calls[0]?.[0] as { onSubmit: (res: TIssue) => Promise<void> } | undefined;
    await props?.onSubmit(issue);
    expect(onSaved).toHaveBeenCalledTimes(1);
  });
});
