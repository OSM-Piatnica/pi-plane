// @vitest-environment happy-dom
/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { act } from "react";
import { createRoot } from "react-dom/client";
import type { Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { EventToPayloadMap, TServerHandler } from "@plane/editor";

type TUpdatePageProperties = (pageIds: string, action: "error", data: EventToPayloadMap["error"]) => void;

const editor = vi.hoisted(() => ({ updatePageProperties: undefined as unknown, serverHandler: undefined as unknown }));
const setToast = vi.hoisted(() => vi.fn());
const fallback = vi.hoisted(() => ({ onTooLargeChange: undefined as unknown }));

// The editor is the boundary: the test calls what it calls when the live server reports an error.
vi.mock("@plane/editor", () => ({
  CollaborativeDocumentEditorWithRef: (props: { updatePageProperties: unknown; serverHandler: unknown }) => {
    editor.updatePageProperties = props.updatePageProperties;
    editor.serverHandler = props.serverHandler;
    return null;
  },
}));
vi.mock("@plane/i18n", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
vi.mock("@plane/blocks/toast", () => ({ setToast }));
vi.mock("@makeplane/propel/components/banner", () => ({
  Banner: ({ title }: { title: string }) => <div role="alert">{title}</div>,
}));

vi.mock("@/hooks/store", () => ({
  usePageStore: () => ({ removePage: vi.fn(), getPageById: () => undefined }),
}));
vi.mock("@/hooks/store/user", () => ({ useUser: () => ({ data: { id: "user-1", display_name: "U" } }) }));
vi.mock("@/hooks/store/use-member", () => ({ useMember: () => ({ getUserDetails: () => undefined }) }));
vi.mock("@/hooks/store/use-workspace", () => ({ useWorkspace: () => ({ getWorkspaceBySlug: () => undefined }) }));
vi.mock("@/hooks/editor", () => ({ useEditorMention: () => ({ fetchMentions: vi.fn() }) }));
vi.mock("@/hooks/use-app-router", () => ({ useAppRouter: () => ({ push: vi.fn() }) }));
vi.mock("@/hooks/use-editor-flagging", () => ({
  useEditorFlagging: () => ({ document: { disabled: [], flagged: [] } }),
}));
vi.mock("@/hooks/use-page-fallback", () => ({
  usePageFallback: (args: { onTooLargeChange: unknown }) => {
    fallback.onTooLargeChange = args.onTooLargeChange;
    return { isFetchingFallbackBinary: false };
  },
}));
vi.mock("@/hooks/use-page-filters", () => ({
  usePageFilters: () => ({ fontSize: "small-font", fontStyle: "sans-serif", isFullWidth: false }),
}));
vi.mock("@/hooks/use-parse-editor-content", () => ({
  useParseEditorContent: () => ({ getEditorMetaData: vi.fn() }),
}));
vi.mock("@/hooks/pages", () => ({
  useExtendedEditorProps: () => ({}),
  usePagesPaneExtensions: () => ({ editorExtensionHandlers: new Map(), navigationPaneExtensions: [] }),
}));
vi.mock("@/components/editor/embeds/mentions", () => ({ EditorMentionsRoot: () => null }));
vi.mock("@/components/pages", () => ({ PageModals: () => null }));
vi.mock("@/components/pages/navigation-pane", () => ({ PageNavigationPaneRoot: () => null }));
vi.mock("@/components/pages/version", () => ({ PageVersionsOverlay: () => null }));
vi.mock("@/components/pages/version/editor", () => ({ PagesVersionEditor: () => null }));
vi.mock("@/components/pages/loaders/page-content-loader", () => ({ PageContentLoader: () => null }));
vi.mock("@/components/pages/editor/toolbar", () => ({ PageEditorToolbarRoot: () => null }));
vi.mock("@/components/pages/editor/header", () => ({ PageEditorHeaderRoot: () => null }));
vi.mock("@/components/pages/editor/summary", () => ({ PageContentBrowser: () => null }));
vi.mock("@/components/pages/editor/ai/menu", () => ({ EditorAIMenu: () => null }));

const { PageRoot } = await import("../../components/pages/editor/page-root");

const tooLarge: EventToPayloadMap["error"] = {
  error_message: "Document is too large to save. Please reduce the content size.",
  error_type: "store",
  error_code: "content_too_large",
  should_disconnect: true,
};

let container: HTMLDivElement;
let root: Root;

const renderPage = (id: string) => {
  const page = { id, isContentEditable: true, editor: { setEditorRef: vi.fn() }, setSyncingStatus: vi.fn() };
  const props = {
    config: { fileHandler: {} },
    handlers: {},
    page,
    storeType: "PROJECT_PAGE",
    webhookConnectionParams: {},
    workspaceSlug: "acme",
  } as unknown as React.ComponentProps<typeof PageRoot>;
  return act(() => root.render(<PageRoot {...props} />));
};

const sendError = (pageId: string, data: EventToPayloadMap["error"]) =>
  act(() => (editor.updatePageProperties as TUpdatePageProperties)(pageId, "error", data));

const backupSave = (pageId: string, isTooLarge: boolean) =>
  act(() => (fallback.onTooLargeChange as (id: string, value: boolean) => void)(pageId, isTooLarge));

const banner = () => container.querySelector('[role="alert"]')?.textContent;

beforeEach(async () => {
  Reflect.set(globalThis, "IS_REACT_ACT_ENVIRONMENT", true);
  setToast.mockClear();
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
  await renderPage("page-1");
});

afterEach(async () => {
  await act(() => root.unmount());
  container.remove();
  Reflect.deleteProperty(globalThis, "IS_REACT_ACT_ENVIRONMENT");
});

describe("a page too large to save", () => {
  it("shows the content limit banner and the save-failed toast", async () => {
    expect(banner()).toBeUndefined();

    await sendError("page-1", tooLarge);

    expect(banner()).toBe("page_content_limit_banner.message");
    expect(setToast).toHaveBeenCalledExactlyOnceWith({
      type: "error",
      title: "page_ui.realtime.save_failed",
      message: "page_content_limit_banner.message",
    });
  });

  it("shows both for an edit too large to send, which the server never reports", async () => {
    await act(() =>
      (editor.serverHandler as TServerHandler).onStateChange({
        stage: { kind: "disconnected", error: { type: "message-too-large", message: "Edit is too large to send" } },
        isServerSynced: false,
        isServerDisconnected: true,
      })
    );

    expect(banner()).toBe("page_edit_too_large_banner.message");
    expect(setToast).toHaveBeenCalledExactlyOnceWith({
      type: "error",
      title: "page_ui.realtime.save_failed",
      message: "page_edit_too_large_banner.message",
    });
  });

  it("does not carry the banner over to another page", async () => {
    await sendError("page-1", tooLarge);
    await renderPage("page-2");

    expect(banner()).toBeUndefined();
  });

  it("brings the banner back when the backup save is refused, until a save succeeds", async () => {
    await backupSave("page-1", true);
    expect(banner()).toBe("page_content_limit_banner.message");

    await backupSave("page-1", false);
    expect(banner()).toBeUndefined();
  });

  it("keeps the advice for a single too-large edit whatever the backup save finds", async () => {
    await sendError("page-1", { ...tooLarge, error_code: "edit_too_large" });
    await backupSave("page-1", true);
    await backupSave("page-1", false);

    expect(banner()).toBe("page_edit_too_large_banner.message");
  });

  it("shows only the toast for another save error", async () => {
    await sendError("page-1", { error_message: "Unable to save the page.", error_type: "store" });

    expect(banner()).toBeUndefined();
    expect(setToast).toHaveBeenCalledExactlyOnceWith(expect.objectContaining({ message: "Unable to save the page." }));
  });
});
