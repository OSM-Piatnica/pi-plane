/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { readdirSync, readFileSync } from "node:fs";
import path from "node:path";
import { describe, expect, it, vi } from "vitest";
import { APP_RAIL_MAX_SWITCH_SHORTCUTS } from "@plane/constants";
import type { TAppRailApp, TAppRailAppKey, TAppRailContext } from "@plane/types";
import {
  getActiveAppRailAppKey,
  getAppRailSwitchKeySequence,
  getEnabledAppRailApps,
  getWorkspaceFeatureFlags,
  hasMultipleAppRailApps,
  validateAppRailApps,
} from "@plane/utils";
import { APP_RAIL_APPS, getAppRailApp } from "@/components/app-rail/registry";
import {
  APP_RAIL_SWITCH_COMMAND_ID_PREFIX,
  APP_RAIL_TOGGLE_COMMAND_ID,
  buildAppRailSwitchCommands,
} from "@/components/app-rail/switch-commands";
import { resolveSequenceKey } from "@/components/power-k/core/physical-digit";
import type { TPowerKContext } from "@/components/power-k/core/types";

const CONTEXT: TAppRailContext = {
  workspaceSlug: "acme",
  workspace: undefined,
  user: undefined,
  workspaceRole: undefined,
  features: getWorkspaceFeatureFlags(undefined),
};

// an app that exists only in this test
const fakeApp = (key: string): TAppRailApp =>
  ({
    key,
    i18n_label: key,
    i18n_switch_label: `app_rail.switch_to.${key}`,
    routeSegments: [key],
    getHref: (workspaceSlug: string) => `/${workspaceSlug}/${key}/`,
    isEnabled: () => true,
  }) as unknown as TAppRailApp;

const Icon = () => null;

const powerKContext = (workspaceSlug: string | undefined) => {
  const push = vi.fn();
  const ctx = { params: { workspaceSlug }, router: { push } } as unknown as TPowerKContext;
  return { ctx, push };
};

// the English locale: every namespace file, merged the way the app sees it
const EN_LOCALE_DIRECTORY = path.resolve(import.meta.dirname, "../../../../packages/i18n/src/locales/en");
const EN_NAMESPACES: unknown[] = readdirSync(EN_LOCALE_DIRECTORY)
  .filter((file) => file.endsWith(".json"))
  .map((file) => JSON.parse(readFileSync(path.join(EN_LOCALE_DIRECTORY, file), "utf8")));

const hasEnglishString = (key: string): boolean =>
  EN_NAMESPACES.some(
    (namespace) =>
      typeof key
        .split(".")
        .reduce<unknown>(
          (node, part) => (node && typeof node === "object" ? (node as Record<string, unknown>)[part] : undefined),
          namespace
        ) === "string"
  );

describe("APP_RAIL_APPS", () => {
  it("is a consistent registry", () => {
    expect(validateAppRailApps(APP_RAIL_APPS)).toEqual([]);
  });

  it("registers Projects first, as the default app", () => {
    expect(APP_RAIL_APPS[0].key).toBe("projects");
    expect(APP_RAIL_APPS[0].isDefault).toBe(true);
    expect(getAppRailApp("projects")).toBe(APP_RAIL_APPS[0]);
  });

  it("offers Projects alone while Initiatives is switched off, so the rail and the switch commands stay off", () => {
    const enabled = getEnabledAppRailApps(APP_RAIL_APPS, CONTEXT);
    expect(enabled.map((app) => app.key)).toEqual<TAppRailAppKey[]>(["projects"]);
    expect(hasMultipleAppRailApps(enabled)).toBe(false);
    expect(buildAppRailSwitchCommands(enabled)).toEqual([]);
  });

  it("keeps the label, link and active state of the former hard-coded Projects item", () => {
    const projects = APP_RAIL_APPS[0];
    expect(projects.i18n_label).toBe("projects");
    expect(projects.getHref("acme")).toBe("/acme/");
    expect(getActiveAppRailAppKey(APP_RAIL_APPS, "/acme/", "acme")).toBe("projects");
    expect(getActiveAppRailAppKey(APP_RAIL_APPS, "/acme/projects/p1/issues/", "acme")).toBe("projects");
    expect(getActiveAppRailAppKey(APP_RAIL_APPS, "/acme/notifications/", "acme")).toBeUndefined();
    expect(getActiveAppRailAppKey(APP_RAIL_APPS, "/acme/settings/", "acme")).toBeUndefined();
  });

  it("registers Initiatives at /:workspaceSlug/initiatives, behind its switch", () => {
    const initiatives = getAppRailApp("initiatives");
    expect(APP_RAIL_APPS.map((app) => app.key)).toEqual<TAppRailAppKey[]>([
      "projects",
      "lite",
      "approvals",
      "initiatives",
      "wiki",
    ]);
    expect(initiatives.getHref("acme")).toBe("/acme/initiatives/");
    expect(getActiveAppRailAppKey(APP_RAIL_APPS, "/acme/initiatives/", "acme")).toBe("initiatives");
    expect(getActiveAppRailAppKey(APP_RAIL_APPS, "/acme/initiatives/abc", "acme")).toBe("initiatives");
    expect(getActiveAppRailAppKey(APP_RAIL_APPS, "/acme/initiatives-old/", "acme")).toBe("projects");
    const on = { ...CONTEXT, features: { ...CONTEXT.features, initiatives: true }, workspaceRole: 15 };
    const enabled = getEnabledAppRailApps(APP_RAIL_APPS, on as TAppRailContext);
    expect(enabled.map((app) => app.key)).toEqual<TAppRailAppKey[]>(["projects", "initiatives"]);
    expect(buildAppRailSwitchCommands(enabled).map((command) => command.keySequence)).toEqual(["g1", "g2"]);
  });

  it("registers the wiki at /:workspaceSlug/wiki, behind its switch, for admins and members", () => {
    const wiki = getAppRailApp("wiki");
    expect(wiki.getHref("acme")).toBe("/acme/wiki/");
    expect(getActiveAppRailAppKey(APP_RAIL_APPS, "/acme/wiki/", "acme")).toBe("wiki");
    expect(getActiveAppRailAppKey(APP_RAIL_APPS, "/acme/wiki/abc", "acme")).toBe("wiki");
    expect(getActiveAppRailAppKey(APP_RAIL_APPS, "/acme/wiki-old/", "acme")).toBe("projects");
    const on = { ...CONTEXT, features: { ...CONTEXT.features, wiki: true } };
    expect(wiki.isEnabled({ ...on, workspaceRole: 5 })).toBe(false);
    expect(wiki.isEnabled({ ...on, workspaceRole: 15 })).toBe(true);
    expect(wiki.isEnabled({ ...on, workspaceRole: undefined })).toBe(false);
    expect(wiki.isEnabled({ ...CONTEXT, workspaceRole: 20 })).toBe(false);
  });

  it("registers My tasks (Lite) at /:workspaceSlug/my-tasks, behind its switch, for every role", () => {
    const lite = getAppRailApp("lite");
    expect(lite.getHref("acme")).toBe("/acme/my-tasks/");
    expect(getActiveAppRailAppKey(APP_RAIL_APPS, "/acme/my-tasks/", "acme")).toBe("lite");
    expect(getActiveAppRailAppKey(APP_RAIL_APPS, "/acme/my-tasks/board", "acme")).toBe("lite");
    expect(getActiveAppRailAppKey(APP_RAIL_APPS, "/acme/my-tasks-old/", "acme")).toBe("projects");
    for (const workspaceRole of [5, 15, 20]) {
      const on = { ...CONTEXT, features: { ...CONTEXT.features, lite: true }, workspaceRole };
      expect(getEnabledAppRailApps(APP_RAIL_APPS, on as TAppRailContext).map((app) => app.key)).toEqual<
        TAppRailAppKey[]
      >(["projects", "lite"]);
    }
    const off = { ...CONTEXT, workspaceRole: 20 };
    expect(getEnabledAppRailApps(APP_RAIL_APPS, off as TAppRailContext).map((app) => app.key)).toEqual<
      TAppRailAppKey[]
    >(["projects"]);
  });

  it("registers Approvals at /:workspaceSlug/approvals, behind its switch, for every role", () => {
    const approvals = getAppRailApp("approvals");
    expect(approvals.getHref("acme")).toBe("/acme/approvals/");
    expect(getActiveAppRailAppKey(APP_RAIL_APPS, "/acme/approvals/", "acme")).toBe("approvals");
    expect(getActiveAppRailAppKey(APP_RAIL_APPS, "/acme/approvals/p1/i1", "acme")).toBe("approvals");
    expect(getActiveAppRailAppKey(APP_RAIL_APPS, "/acme/approvals-old/", "acme")).toBe("projects");
    for (const workspaceRole of [5, 15, 20]) {
      const on = { ...CONTEXT, features: { ...CONTEXT.features, approvals: true }, workspaceRole };
      expect(getEnabledAppRailApps(APP_RAIL_APPS, on as TAppRailContext).map((app) => app.key)).toEqual<
        TAppRailAppKey[]
      >(["projects", "approvals"]);
    }
    const off = { ...CONTEXT, workspaceRole: 20 };
    expect(getEnabledAppRailApps(APP_RAIL_APPS, off as TAppRailContext).map((app) => app.key)).toEqual<
      TAppRailAppKey[]
    >(["projects"]);
  });

  it("uses labels that exist in the English locale", () => {
    for (const app of APP_RAIL_APPS) {
      expect(hasEnglishString(app.i18n_label)).toBe(true);
      expect(hasEnglishString(app.i18n_switch_label)).toBe(true);
    }
  });
});

describe("buildAppRailSwitchCommands", () => {
  const twoApps = [APP_RAIL_APPS[0], fakeApp("approvals")];

  it("returns nothing for no app or a single app", () => {
    expect(buildAppRailSwitchCommands([])).toEqual([]);
    expect(buildAppRailSwitchCommands([APP_RAIL_APPS[0]])).toEqual([]);
  });

  it("creates one navigation command per app, in rail order, with g1, g2, ... sequences", () => {
    const commands = buildAppRailSwitchCommands(twoApps);
    expect(commands.map((command) => command.id)).toEqual([
      `${APP_RAIL_SWITCH_COMMAND_ID_PREFIX}projects`,
      `${APP_RAIL_SWITCH_COMMAND_ID_PREFIX}approvals`,
    ]);
    expect(commands.map((command) => command.keySequence)).toEqual(["g1", "g2"]);
    expect(commands.map((command) => command.i18n_title)).toEqual([
      "app_rail.switch_to.projects",
      "app_rail.switch_to.approvals",
    ]);
    expect(commands.every((command) => command.group === "navigation" && command.closeOnSelect)).toBe(true);
  });

  it("navigates to the app's href", () => {
    const { ctx, push } = powerKContext("acme");
    const [, approvals] = buildAppRailSwitchCommands(twoApps);
    if (approvals.type !== "action") throw new Error("expected an action command");
    void approvals.action(ctx);
    expect(push).toHaveBeenCalledWith("/acme/approvals/");
  });

  it("is hidden, disabled and inert outside a workspace", () => {
    const { ctx, push } = powerKContext(undefined);
    const [projects] = buildAppRailSwitchCommands(twoApps);
    expect(projects.isVisible(ctx)).toBe(false);
    expect(projects.isEnabled(ctx)).toBe(false);
    if (projects.type !== "action") throw new Error("expected an action command");
    void projects.action(ctx);
    expect(push).not.toHaveBeenCalled();

    const inWorkspace = powerKContext("acme").ctx;
    expect(projects.isVisible(inWorkspace)).toBe(true);
    expect(projects.isEnabled(inWorkspace)).toBe(true);
  });

  it("attaches the icons it is given", () => {
    const [projects, approvals] = buildAppRailSwitchCommands(twoApps, { projects: Icon });
    expect(projects.icon).toBe(Icon);
    expect(approvals.icon).toBeUndefined();
  });

  it("leaves apps beyond the ninth without a shortcut", () => {
    const manyApps = Array.from({ length: APP_RAIL_MAX_SWITCH_SHORTCUTS + 2 }, (_, index) => fakeApp(`app${index}`));
    const commands = buildAppRailSwitchCommands(manyApps);
    expect(commands).toHaveLength(manyApps.length);
    expect(commands[APP_RAIL_MAX_SWITCH_SHORTCUTS - 1].keySequence).toBe("g9");
    expect(commands[APP_RAIL_MAX_SWITCH_SHORTCUTS].keySequence).toBeUndefined();
  });
});

describe("app switching shortcuts", () => {
  // every key sequence and single-key shortcut written as a literal in the command palette sources
  const collectLiterals = (directory: string, found: { sequences: Set<string>; singles: Set<string> }) => {
    for (const entry of readdirSync(directory, { withFileTypes: true })) {
      const entryPath = path.join(directory, entry.name);
      if (entry.isDirectory()) collectLiterals(entryPath, found);
      else if (/\.tsx?$/.test(entry.name)) {
        const source = readFileSync(entryPath, "utf8");
        for (const match of source.matchAll(/\bkeySequence:\s*"([^"]+)"/g)) found.sequences.add(match[1]);
        for (const match of source.matchAll(/\bshortcut:\s*"([^"]+)"/g)) found.singles.add(match[1]);
      }
    }
    return found;
  };
  const existing = collectLiterals(path.resolve(import.meta.dirname, "../../components/power-k"), {
    sequences: new Set(),
    singles: new Set(),
  });
  const generated = Array.from({ length: APP_RAIL_MAX_SWITCH_SHORTCUTS }, (_, index) =>
    getAppRailSwitchKeySequence(index)
  );

  it("finds the existing bindings it checks against", () => {
    expect(existing.sequences.has("gh")).toBe(true);
    expect(existing.singles.size).toBeGreaterThan(0);
  });

  it("do not collide with a key sequence of the command palette", () => {
    for (const sequence of generated) {
      expect(sequence).toMatch(/^g[1-9]$/);
      expect(existing.sequences.has(sequence as string)).toBe(false);
    }
  });

  it("reuse an existing sequence prefix, so no single-key shortcut gets shadowed", () => {
    // a sequence prefix swallows the single-key shortcut on the same key (see ShortcutHandler)
    const existingPrefixes = new Set([...existing.sequences].map((sequence) => sequence[0]));
    expect(existingPrefixes.has("g")).toBe(true);
    expect(existing.singles.has("g")).toBe(false);
    // and no existing sequence continues past a generated one or stops short of it
    for (const sequence of existing.sequences) {
      expect(generated.some((own) => own?.startsWith(sequence) || sequence.startsWith(own as string))).toBe(false);
    }
  });
});

describe("app rail docking command", () => {
  const twoApps = [APP_RAIL_APPS[0], fakeApp("approvals")];
  const findToggle = (commands: ReturnType<typeof buildAppRailSwitchCommands>) =>
    commands.find((command) => command.id === APP_RAIL_TOGGLE_COMMAND_ID);

  it("offers to dock a collapsed rail, which no longer renders its own menu", () => {
    const toggle = vi.fn();
    const command = findToggle(buildAppRailSwitchCommands(twoApps, {}, { isCollapsed: true, toggle }));
    expect(command?.i18n_title).toBe("app_text.navigation.dock_app_rail");
    expect(command?.keySequence ?? command?.shortcut ?? command?.modifierShortcut).toBeUndefined();
    const { ctx } = powerKContext("acme");
    expect(command?.isVisible(ctx)).toBe(true);
    expect(command?.isEnabled(ctx)).toBe(true);
    if (command?.type !== "action") throw new Error("expected an action command");
    void command.action(ctx);
    expect(toggle).toHaveBeenCalledTimes(1);
  });

  it("offers to undock a docked rail", () => {
    const command = findToggle(buildAppRailSwitchCommands(twoApps, {}, { isCollapsed: false, toggle: vi.fn() }));
    expect(command?.i18n_title).toBe("app_text.navigation.undock_app_rail");
  });

  it("uses titles that exist in the English locale", () => {
    expect(hasEnglishString("app_text.navigation.dock_app_rail")).toBe(true);
    expect(hasEnglishString("app_text.navigation.undock_app_rail")).toBe(true);
  });

  it("is absent with a single app, and outside a workspace shell", () => {
    const docking = { isCollapsed: true, toggle: vi.fn() };
    expect(buildAppRailSwitchCommands([APP_RAIL_APPS[0]], {}, docking)).toEqual([]);
    expect(findToggle(buildAppRailSwitchCommands(twoApps, {}))).toBeUndefined();
  });
});

describe("resolveSequenceKey", () => {
  const sequences = new Map([
    ["g1", "switch_app_projects"],
    ["g2", "switch_app_approvals"],
    ["gh", "nav_home"],
  ]);
  const withAmpersand = new Map([...sequences, ["g&", "hypothetical"]]);

  it("keeps a digit typed directly", () => {
    expect(resolveSequenceKey(sequences, "g", "1", "Digit1")).toBe("1");
    expect(resolveSequenceKey(sequences, "g", "1", "Numpad1")).toBe("1");
  });

  it("reads the digit key of AZERTY, Czech and Slovak layouts as its digit after a prefix", () => {
    expect(resolveSequenceKey(sequences, "g", "&", "Digit1")).toBe("1"); // fr
    expect(resolveSequenceKey(sequences, "g", "+", "Digit1")).toBe("1"); // cs, sk
    expect(resolveSequenceKey(sequences, "g", "é", "Digit2")).toBe("2");
  });

  it("prefers a sequence the typed character completes or continues", () => {
    expect(resolveSequenceKey(withAmpersand, "g", "&", "Digit1")).toBe("&");
  });

  it("does nothing without a pending sequence, so single keys keep their meaning", () => {
    expect(resolveSequenceKey(sequences, "", "&", "Digit1")).toBe("&");
  });

  it("does nothing when the digit completes no sequence, or the key is not a digit key", () => {
    expect(resolveSequenceKey(sequences, "g", "(", "Digit5")).toBe("(");
    expect(resolveSequenceKey(sequences, "g", "h", "KeyH")).toBe("h");
    expect(resolveSequenceKey(sequences, "o", "&", "Digit1")).toBe("&");
  });
});
