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
- A click on a work item opens its [simple detail](#work-item-detail) in Lite; Ctrl or Cmd and click opens it in a
  new tab. The lists reload when the window gets the focus again, when the page is opened again, and with the
  refresh button.
- On a narrow screen the sidebar folds away and each row wraps; see [On a phone](#on-a-phone).

### Board

`/:workspaceSlug/my-tasks/board/`: the person's work items across their projects, in three columns by state
group, with quick add and a two-week strip above them.

| Column      | State groups       | Which work items                                 |
| ----------- | ------------------ | ------------------------------------------------ |
| To do       | backlog, unstarted | open, assigned to me                             |
| In progress | started            | open, assigned to me                             |
| Done        | completed          | assigned to me and completed in the last 14 days |

- "Assigned to me" means assigned to the person directly, as the "Assigned" filter of the Projects app does; work
  items assigned only to a group of theirs are not on the board (the home's lists include them). Cancelled work
  items are not shown. Open work items are ordered by due date, then planned start; done ones with the latest
  completed first. The board loads up to 300 open and 50 done work items; a line says when there are more.
- **Moving a work item**: drag it to another column, or use its arrow buttons (for the keyboard and for touch
  screens). It gets the project's default state of that group: the project's default state when it lies in the
  column (it usually does for To do), otherwise the first state of the group by order (for To do, unstarted before
  backlog). The card moves at once and goes back, with a message, when the server refuses (for example a workflow
  rule or open sub-items). A project without a state for the column says so.
- **Quick add**: name, project (those where the person may create work items), due date and "after task". The new
  work item is assigned to the person and gets the project's default state. "After task" offers the open work
  items on the board; choosing one adds a single "blocked by" relation from the new work item to it. Nothing
  else: no lag, no other relation types, no dates moved. If the relation cannot be added (for example it would
  close a cycle), the work item stays and a warning says so.
- **Two-week strip**: fourteen days from the start of the current week (the person's, project's or workspace's
  first day of the week), each with the number of open work items due that day; their names show on hover. A
  click on a day makes it the due date of the next quick add, and a second click clears it.
- There is no timeline in Lite; planning with dates and dependencies stays in the Projects app.
- A click on a card opens the work item's simple detail, as on the home.

### Work item detail

`/:workspaceSlug/my-tasks/<KEY>-<n>/` (for example `/my-tasks/ABC-12/`), opened from the home, the board, the
checklist and the relations. The address is the work item's key, the same as `/browse/ABC-12/` of the Projects app,
so it can be shared and opened from an email. A page was chosen over a panel because a link must open it directly
and the browser's back button must leave it; `board` is not a key (no number), so the two routes never clash.

What it shows, with the stores, editors and services of the Projects detail (nothing is duplicated in the API):

- **Title and description**, edited with the same editors.
- **State**: the state select of the Projects app, offering the project's states grouped by state group (as the
  board's columns are) and only those the project's workflow allows. Not for acceptances and reviews: their state
  belongs to the acceptance engine.
- **Assignees**, with "Assign to me".
- **Dates**: start, finish, due date and duration, the planning dates of the Projects detail. Date modes, the
  server's relation checks, their notices and the shift offers are the same (the Lite layout mounts the
  confirmation dialogs the store opens).
- **Sub-items as a checklist**: a box moves the sub-item to the project's default state of the Done column, or back
  to To do's. Sub-items of an acceptance (reviews) cannot be ticked by hand.
- **Blocked by / blocking**, as links to those work items' Lite detail.
- **Attachments** with the document viewer (PDF, images), upload and delete as in the Projects detail.
- **Comments** and the comment editor. No activity feed or filters.
- **Review decision**, when the work item is a review (a step of an [acceptance](acceptance.md)): the step, its
  status, the acceptance it belongs to, and for the step's approver "Approve" and "Request corrections" (with a
  required comment). It calls the acceptance's approval endpoints; the acceptance panel with versions, workflow and
  history is the Projects app's. An acceptance itself shows a note pointing there.

Not shown: cycles, modules, estimates, labels, properties, activity, priority, parent. "Open in Projects" at the top
opens the same work item in the Projects app. A work item the person may not see gives "This work item is not
available", as in the Projects app (the same API call decides, guests included).

## On a phone

A link from an email opens on a phone, so the three pages (home, board, detail) are laid out for 360 px and up. The
phone layout applies below 768 px (Tailwind's `md`, where the shell also collapses its sidebar); above it nothing
changed. The rules are Tailwind `max-md:` classes; the decisions are in `apps/web/helpers/lite-mobile.ts` with tests.

- **Sidebar**: collapsed behind the sidebar button of the page header, the shell's own mechanism (the Projects app
  uses the same). The Projects header hides that button on an address with a `workItem` parameter, which Lite's
  `/my-tasks/<KEY>-<n>/` also has, so on a phone a work item opened from an email had no way back; Lite's addresses
  now always show it. Choosing a page in the sidebar closes it.
- **Tap targets**: the main actions are at least 44 px high: sidebar button, refresh, the board's arrow buttons and
  "Show more", quick add's fields and button, the state, assignee and date controls, "Assign to me", "Approve",
  "Request corrections", the comment button, the attachment button, checklist rows and relation links.
  Text fields use 16 px text on a phone, because iOS zooms in on smaller text.
- **Home**: a row's due date moves under its name; the lines about what holds a work item up wrap instead of being cut.
- **Board**: the columns are stacked (they are three columns from 768 px). A column renders its first 8 cards and a
  "Show N more" button; the arrow buttons are the move control (drag is for a mouse). Quick add is one field per line,
  and the two-week strip stays under it as two rows of seven days.
- **Detail**: for a review, "Approve" and "Request corrections" are also in a bar fixed to the bottom of the page,
  so they stay reachable on a long page; the bar hides while a text field has the focus (the on-screen keyboard)
  and the corrections form scrolls its field into view and focuses it. On a larger screen the buttons stay in the
  review's card as before.
- **Dialogs**: the reschedule, duplicate-cancel and parent-reopen dialogs and the document viewer come from
  `@makeplane/propel`: they are as wide as the screen less 1 rem (the viewer is full screen), and their buttons stack
  on a phone. Nothing was changed there.
- **Long words**: names break anywhere (`break-words`); labels wrap. Not verified in a browser for every language.

Known limits: the date and the names on a strip day show on hover only (a tap picks the day); the shared property
rows keep their 120 px label column; the shell's height is `100%`, not `dvh`, so a browser's address bar can cover
the bottom of the page on some phones.

## Where things live

| File                                         | Content                                                     |
| -------------------------------------------- | ----------------------------------------------------------- |
| `packages/types/src/focus.ts`                | the types of the focus endpoint's answer                    |
| `apps/web/services/focus.service.ts`         | `GET /api/workspaces/:slug/focus/`                          |
| `apps/web/store/lite.store.ts`               | `LiteStore` (`useLite()`): the focus lists and the sections |
| `apps/web/helpers/lite.ts`                   | pure logic: focus lists to home sections                    |
| `apps/web/components/lite/`                  | the home, its rows, the sidebar navigation, the board       |
| `apps/web/components/lite/detail/`           | the work item detail and its parts                          |
| `apps/web/helpers/lite-detail.ts`            | pure logic: addresses, checklist, review decision           |
| `apps/web/tests/unit/lite-detail.test.ts`    | tests of the detail logic and the store's approvals         |
| `apps/web/app/(all)/[workspaceSlug]/(lite)/` | the app's layout, sidebar and pages                         |
| `apps/web/components/app-rail/registry.ts`   | the app's rail entry (`lite`, route segment `my-tasks`)     |
| `apps/api/plane/utils/workspace_features.py` | `lite` marked available                                     |
| `apps/web/tests/unit/lite-home.test.ts`      | tests of the sections and the store                         |
| `packages/types/src/lite.ts`                 | the board's work item, columns and quick add data           |
| `apps/web/services/lite.service.ts`          | the board's calls (existing endpoints, see below)           |
| `apps/web/helpers/lite-board.ts`             | pure logic: columns, target state, calendar strip           |
| `apps/web/tests/unit/lite-board.test.ts`     | tests of the board logic and the store                      |
| `apps/web/helpers/lite-mobile.ts`            | pure logic: phone width, touch classes, column limit        |
| `apps/web/tests/unit/lite-mobile.test.ts`    | tests of the phone layout decisions                         |

No API endpoint was added; the review decision calls the approval endpoints of step C1 through `lite.service.ts`. The home uses the focus endpoint of step D9; the board uses endpoints of the Projects
app: the workspace work item list (`GET /api/workspaces/:slug/issues/` with `assignees`, `state_group` and
`completed_at`), work item create and update, and the work item relation endpoint (`relation_type: blocked_by`).
