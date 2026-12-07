/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { HocuspocusProvider } from "@hocuspocus/provider";
import { Editor } from "@tiptap/core";
import { Collaboration } from "@tiptap/extension-collaboration";
import { StarterKit } from "@tiptap/starter-kit";
import { afterEach, describe, expect, it } from "vitest";
import { Awareness, applyAwarenessUpdate, encodeAwarenessUpdate } from "y-protocols/awareness";
import * as Y from "yjs";
import { CollaborationCursorExtension } from "../collaboration-cursor";

type TPeer = { editor: Editor; awareness: Awareness; doc: Y.Doc };

const peers: TPeer[] = [];

/** One editor on its own Y.Doc, with the awareness a provider would hold */
const createPeer = (name: string, color: string): TPeer => {
  const doc = new Y.Doc();
  const awareness = new Awareness(doc);
  const provider = {
    document: doc,
    awareness,
    setAwarenessField: (field: string, value: unknown) => awareness.setLocalStateField(field, value),
  } as unknown as HocuspocusProvider;
  const editor = new Editor({
    element: document.createElement("div"),
    extensions: [
      StarterKit.configure({ undoRedo: false }),
      Collaboration.configure({ document: doc }),
      CollaborationCursorExtension(provider, { name, color }),
    ],
  });
  // the plugin publishes the caret of an editor that has focus; happy-dom has no real focus
  editor.view.hasFocus = () => true;
  const peer = { editor, awareness, doc };
  peers.push(peer);
  return peer;
};

/** What the websocket does: documents and awareness states travel both ways */
const connect = (a: TPeer, b: TPeer) => {
  const relay = (from: TPeer, to: TPeer) => {
    from.doc.on("update", (update: Uint8Array, origin: unknown) => {
      if (origin !== "remote") Y.applyUpdate(to.doc, update, "remote");
    });
    from.awareness.on("update", ({ added, updated, removed }: Record<string, number[]>) => {
      const changed = [...added, ...updated, ...removed];
      applyAwarenessUpdate(to.awareness, encodeAwarenessUpdate(from.awareness, changed), "remote");
    });
  };
  relay(a, b);
  relay(b, a);
};

afterEach(() => {
  peers.splice(0).forEach((peer) => peer.editor.destroy());
});

const tick = () => new Promise((resolve) => setTimeout(resolve, 20));

const carets = (peer: TPeer) =>
  [...peer.editor.view.dom.querySelectorAll(".collaboration-cursor__label")].map((element) => element.textContent);

describe("CollaborationCursorExtension", () => {
  it("publishes the name and color of the person", () => {
    const { awareness } = createPeer("Ann", "#ff0000");
    expect(awareness.getLocalState()?.user).toEqual({ name: "Ann", color: "#ff0000" });
  });

  it("shows the caret of the other editor, labeled with the name, and not the own one", async () => {
    const ann = createPeer("Ann", "#ff0000");
    const bob = createPeer("Bob", "#0000ff");
    connect(ann, bob);
    ann.editor.commands.insertContent("hello");
    await tick();
    ann.editor.commands.focus("end");
    bob.editor.commands.focus("start");
    await tick();

    expect(carets(bob)).toEqual(["Ann"]);
    expect(carets(ann)).toEqual(["Bob"]);
  });

  it("removes the caret when the other person leaves", async () => {
    const ann = createPeer("Ann", "#ff0000");
    const bob = createPeer("Bob", "#0000ff");
    connect(ann, bob);
    ann.editor.commands.insertContent("hello");
    await tick();
    ann.editor.commands.focus("end");
    await tick();
    expect(carets(bob)).toEqual(["Ann"]);

    ann.awareness.setLocalState(null);
    await tick();
    expect(carets(bob)).toEqual([]);
  });
});
