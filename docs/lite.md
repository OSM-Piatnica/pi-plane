<!--
Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
SPDX-License-Identifier: AGPL-3.0-only
See the LICENSE file for details.
-->

# My tasks (Lite)

"My tasks" is a small app for people who only need to see and move their own work: what to do now, what waits
for someone, who waits for them, what to approve and what is late. It is a separate app in the [app rail](app-rail.md),
not a mode that hides parts of the Projects app. Both apps open the same work items through the same API, so
nothing is kept twice.

## Who gets it

- A workspace admin switches it on in workspace settings, "Features" (the `lite` switch, see
  [workspace-features.md](workspace-features.md)). While it is off the app has no rail item, no command and its
  address leads to the default app.
- Once it is on, every member of the workspace has it, guests included. Guests see only the work items they may
  see in the Projects app.
- A person who wants to land in it sets it as their default app in the customise navigation dialog ("Apps").
  A default per role (for example "guests land in My tasks") is step E4 of the roadmap.

## Pages

The app lives at `/:workspaceSlug/my-tasks/`. Its sidebar lists its pages.

### Today and next

The home page shows the [focus lists](focus.md) of the person as plain sections, in this order:

| Section                  | What is in it                                                                                     | Focus list      |
| ------------------------ | ------------------------------------------------------------------------------------------------- | --------------- |
| To do now                | my open work items that nothing holds up in their start; those that start later say when          | `next`          |
| Waiting on someone       | my open work items held up by another one, with what holds them (key, name, assignees)            | `blocked`       |
| Someone is waiting on me | other people's open work items held up by mine, with whose they are and which of mine holds them  | `waiting_on_us` |
| To approve               | work items on which my department is the approver; shown while RACI is on or the list has entries | `to_approve`    |
| Overdue                  | my open work items whose due date or planned finish has passed, in red                            | `overdue`       |

- Each section shows its count and up to 100 work items (`?limit=100`); when more match, a line says so. The
  rest are in the Projects app.
- A predecessor the person may not see is only counted ("and 2 work items you cannot see").
- A click on a work item opens the peek view of the Projects app, where it can be edited; Ctrl or Cmd and click
  opens its page in a new tab. The simple detail view of Lite is step E3 of the roadmap; until then the peek view
  is used. The lists reload when the peek view closes, when the window gets the focus again, and with the
  refresh button.
- On a narrow screen the sidebar folds away and each row wraps; the full mobile pass is step E5.

## Where things live

| File                                         | Content                                                     |
| -------------------------------------------- | ----------------------------------------------------------- |
| `packages/types/src/focus.ts`                | the types of the focus endpoint's answer                    |
| `apps/web/services/focus.service.ts`         | `GET /api/workspaces/:slug/focus/`                          |
| `apps/web/store/lite.store.ts`               | `LiteStore` (`useLite()`): the focus lists and the sections |
| `apps/web/helpers/lite.ts`                   | pure logic: focus lists to home sections                    |
| `apps/web/components/lite/`                  | the home, its rows, the sidebar navigation, the peek view   |
| `apps/web/app/(all)/[workspaceSlug]/(lite)/` | the app's layout, sidebar and pages                         |
| `apps/web/components/app-rail/registry.ts`   | the app's rail entry (`lite`, route segment `my-tasks`)     |
| `apps/api/plane/utils/workspace_features.py` | `lite` marked available                                     |
| `apps/web/tests/unit/lite-home.test.ts`      | tests of the sections and the store                         |

No API endpoint was added: the home uses the focus endpoint of step D9.
