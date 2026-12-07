/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { HocuspocusProvider } from "@hocuspocus/provider";
import { Extension } from "@tiptap/core";
import { yCursorPlugin } from "@tiptap/y-tiptap";
// types
import type { TUserDetails } from "@/types";

type TCursorUser = Pick<TUserDetails, "name" | "color">;

/** The caret of another person: a colored line with their name above it */
const buildCursor = (user: TCursorUser): HTMLElement => {
  const cursor = document.createElement("span");
  cursor.classList.add("collaboration-cursor__caret");
  cursor.style.borderColor = user.color;
  const label = document.createElement("div");
  label.classList.add("collaboration-cursor__label");
  label.style.backgroundColor = user.color;
  label.textContent = user.name;
  cursor.append(document.createTextNode("⁠"), label, document.createTextNode("⁠"));
  return cursor;
};

/** The selection of another person, in their color */
const buildSelection = (user: TCursorUser) => ({
  class: "collaboration-cursor__selection",
  style: `background-color: ${user.color}33`,
});

/**
 * Shows where the other people editing the same document have their caret and selection. The awareness of the
 * provider carries each person's name and color (`user`) and position (`cursor`); the own caret is never drawn.
 * Must come after the collaboration extension, which provides the y-sync state the plugin reads.
 */
export const CollaborationCursorExtension = (provider: HocuspocusProvider, user: TCursorUser) =>
  Extension.create({
    name: "collaborationCursor",
    addProseMirrorPlugins() {
      provider.setAwarenessField("user", { name: user.name, color: user.color });
      return [
        yCursorPlugin(provider.awareness!, {
          cursorBuilder: buildCursor,
          selectionBuilder: buildSelection,
        }),
      ];
    },
  });
