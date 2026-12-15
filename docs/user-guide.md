<!--
Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
SPDX-License-Identifier: AGPL-3.0-only
See the LICENSE file for details.
-->

# Pi-Plane user guide

This guide is for the people who use Pi-Plane every day: it shows how to find your way around, plan and track
work, and set up your own account. It does not cover installing or running the server (see the
[self-hosting guide](../deployments/cli/community/README.md)). Workspace and instance administrators will find a
short section at the end; the feature documents linked along the way go deeper.

The screenshots come from a demo workspace ("Acme Dairy") in English. Pi-Plane speaks many languages, see
[Your profile and preferences](#your-profile-and-preferences). What you see can differ a little, because a workspace
admin decides which parts of Pi-Plane are switched on.

## Contents

1. [Signing in](#signing-in)
2. [Finding your way](#finding-your-way)
3. [Projects](#projects)
4. [Work items](#work-items)
5. [Planning with dates](#planning-with-dates)
6. [Cycles, modules, views and pages](#cycles-modules-views-and-pages)
7. [Analytics](#analytics)
8. [Notifications](#notifications)
9. [My tasks](#my-tasks)
10. [Approvals, Initiatives and Wiki](#approvals-initiatives-and-wiki)
11. [Departments, groups and RACI](#departments-groups-and-raci)
12. [Your profile and preferences](#your-profile-and-preferences)
13. [For workspace admins](#for-workspace-admins)
14. [Tips](#tips)

## Signing in

Open the address of your Pi-Plane (your IT team gives it to you) and type your work email.

![The sign-in page](assets/user-guide/sign-in.png)

Depending on how your instance is set up you then continue with a password, a one-time code sent to your email, or a
single sign-on button such as Microsoft Entra ID (see [sso.md](sso.md)). If somebody invited you to a workspace, open
the link in the invitation email: you join the workspace when you sign in. In some companies everybody with a company
email address joins the company workspace automatically ([auto-join-workspace.md](auto-join-workspace.md)).

The first time you sign in, Pi-Plane asks for your name and, if you have no invitation, offers to create a workspace.
A **workspace** is the home of one organisation or team: it holds your projects, people and settings.

## Finding your way

![The home page of a workspace](assets/user-guide/home.png)

The screen has four parts:

- **The top bar.** The workspace menu (top left) switches workspace, opens settings and signs you out. The search
  field is the command palette (below). On the right are your inbox (notifications), help and your profile.
- **The app rail** (narrow bar at the far left). Each item is an app: **Projects**, **My tasks**, **Approvals**,
  **Initiatives** and **Wiki**, followed by **Settings**. You only see the apps your workspace has switched on
  ([app-rail.md](app-rail.md)). Press <kbd>G</kbd>, then the number of an app, to jump to it. You can hide apps and
  reorder them in the "customise navigation" dialog, and choose which app you land in.
- **The sidebar.** In Projects it holds **Home**, **Drafts**, **Your work**, **Stickies**, the workspace pages
  (**Projects** and **More**, which holds further workspace pages such as Analytics) and the list of your projects. Open a project to get its own
  entries: **Work items**, **Cycles**, **Modules**, **Views** and **Pages**.
- **The main area**, which shows the page you opened.

**Home** greets you and shows your quick links, the work you opened recently, and stickies (small notes only you
see). Use **Manage widgets** to choose what the page shows.

### The command palette

Press <kbd>Ctrl</kbd>+<kbd>K</kbd> (<kbd>⌘</kbd>+<kbd>K</kbd> on a Mac), or click the search field, and type what you
want: a command, a work item, a project or a page.

![The command palette](assets/user-guide/command-palette.png)

Many commands have a two-key shortcut shown on the right, for example <kbd>N</kbd> then <kbd>I</kbd> creates a new work
item, and <kbd>O</kbd> then <kbd>C</kbd> opens a cycle. Switch on **Workspace level** to search the whole workspace
instead of the current project.

## Projects

A **project** is where a team plans and tracks one body of work. Open **Projects** in the sidebar to see all the
projects of the workspace.

![The list of projects](assets/user-guide/projects.png)

- **Create a project** with the button on this page (or the command palette). Give it a name and a short
  **identifier** (the letters in front of every work item number, for example `ACMED-12`), and choose its network:
  **Public** projects can be found and joined by everybody in the workspace; **Secret** projects are visible only to
  their members (workspace admins can still list them).
- **Join** a public project from its card, or ask a project admin to add you.
- **Project settings** (the project's menu, or **Settings** in the app rail) hold the members and their roles, states,
  labels, estimates, and the project **features**: cycles, modules, views, pages, intake, epics and more can be
  switched on or off per project.
- **Duplicate project** copies the configuration of a project, so a well-set-up project can serve as a template
  ([duplicating-projects.md](duplicating-projects.md)).
- A project can be shared read-only on the web with a public link ([web-sharing.md](web-sharing.md)).

![Project settings](assets/user-guide/project-settings.png)

Roles decide what you may do. In a project you are an **Admin**, a **Member** or a **Guest**. Guests see only the
work items they created themselves, and cannot change project settings.

## Work items

A **work item** is one piece of work: a task, a bug, a question. Everything else in Pi-Plane (cycles, modules,
timelines, notifications) is built from work items.

### Creating one

Click **Add work item** at the top right of a project (or **New work item** in the sidebar, or <kbd>N</kbd> then
<kbd>I</kbd>).

![Creating a work item](assets/user-guide/create-work-item.png)

Only the title is required. You can set the **state** (Backlog, To do, In Progress, Done, ...), **priority**,
**assignees**, **labels**, the **start**, **finish** and **due** dates, a **duration**, the **cycle** and **module**
and a **parent** work item. Turn on **Create more** to keep the dialog open and add several in a row. A work item can
also start from a **template** (workspace settings, "Work item templates"). The description accepts markdown
([markdown-in-descriptions.md](markdown-in-descriptions.md)).

### Layouts

The project's work items can be shown five ways. Switch with the icons at the top right; Pi-Plane remembers your
choice per project.

| Layout                  | Use it to                                                                         |
| ----------------------- | --------------------------------------------------------------------------------- |
| **List**                | read and sort everything at a glance, change a value inline                       |
| **Board**               | move work between states by dragging cards (the board groups by state by default) |
| **Calendar**            | see work on the days it is due                                                    |
| **Table** (spreadsheet) | compare many properties side by side and edit them in cells                       |
| **Timeline** (Gantt)    | see start and finish dates as bars and the dependencies between them              |

![List layout](assets/user-guide/layout-list.png)

![Board layout](assets/user-guide/layout-kanban.png)

![Calendar layout](assets/user-guide/layout-calendar.png)

![Table layout](assets/user-guide/layout-spreadsheet.png)

![Timeline layout](assets/user-guide/layout-gantt-chart.png)

### Filters and display

**Filters** (the funnel icon) narrow the list. Besides the usual State, Assignees, Priority, Label, Cycle, Module and
date filters, Pi-Plane adds **Critical path** and **Waiting on external parties**. **Display** changes how work is
grouped, ordered and which properties and sub-work items are shown. Save a useful combination as a
[view](#cycles-modules-views-and-pages).

![The filter menu](assets/user-guide/filters.png)

![The display menu](assets/user-guide/display.png)

### The work item page

Click a work item to open it. The left side holds the title, the description (a rich editor: headings, lists,
checklists, code, images, mentions with <kbd>@</kbd>), and below it buttons to **add a sub-work item**, **add a
relation** (for example blocks, is blocked by, duplicates, relates to), **add a link** and **attach** files. Under
**Activity** you see the history and the comments; write a comment at the bottom, and use <kbd>@</kbd> to mention a
colleague, who then gets a notification.

![A work item](assets/user-guide/work-item.png)

The **Properties** panel on the right holds the state, assignees, **group assignees** (whole user groups, see
[below](#departments-groups-and-raci)), priority, the dates and **date mode**, **external wait**, modules, cycle,
parent and labels. **Subscribe** (top right) gives you notifications about a work item you are not assigned to; you
are subscribed automatically to work items you create, are assigned to or comment on.

Work items can be **archived** or **deleted** from the **...** menu; archived work items can be found and restored
in the project's archives.

## Planning with dates

Pi-Plane has more than one date on a work item, because real work rarely has just one:

- **Start date**, **finish date** (the planned end, where the timeline bar stops) and **due date** (the deadline).
- **Date mode** says how to read them: sometimes only the start is firm and the end depends on a supplier, sometimes
  the deadline is firm and the start follows. See [date-modes.md](date-modes.md).
- **External wait** marks a work item as waiting on somebody outside the team. These items show up in the filter
  "Waiting on external parties".
- **Relations** between work items (for example "blocked by") become dependencies on the timeline.

On the **Timeline** layout the buttons above the chart add more:

- **Roll up dates** shows a parent's bar spanning its sub-work items.
- **Critical path** marks the work items that decide when the project can end, and shows **float** (how long a
  work item can slip) and **needed by** ([critical-path.md](critical-path.md)).
- **Baseline** saves the current plan and shows later how far each work item has moved from it
  ([baselines.md](baselines.md)).
- **Week / Month / Quarter** change the scale, **Today** jumps to the current date.

## Cycles, modules, views and pages

**Cycles** are time-boxed periods of work (sprints). A cycle has start and end dates; the active cycle shows its
progress, a burn-down chart and a breakdown by assignee or label. Add work items to it from the work item or by
dragging.

![Cycles](assets/user-guide/cycles.png)

**Modules** group work items that belong to one feature or area, independent of time. A module has a status
(Backlog, Planned, In progress, ...), optional dates and a lead. Unlike a cycle, a work item can be in several modules.

![Modules](assets/user-guide/modules.png)

**Views** are saved filters. Set up filters and display on the work item page, then **save** them as a view with a
name; share it with the project, and open it again with one click.

![Views](assets/user-guide/views.png)

**Pages** are documents inside the project: meeting notes, decisions, specifications. They use the same editor as
work item descriptions, with several people able to edit at the same time.

![Pages](assets/user-guide/pages.png)

**Intake** (switch it on in project settings, "Features") collects requests from people outside the project. A
project admin accepts, declines, snoozes or marks them as duplicates; an accepted request becomes a work item.

**Epics** (also a project feature) are work items that group other work items, with their own progress
([epics.md](epics.md)).

## Analytics

**Analytics** (sidebar, **More**) summarises a workspace: people, projects, work items, cycles, and per-project
insight. The **Work items** tab breaks work down by state, priority, assignee and more over time.

![Analytics](assets/user-guide/analytics.png)

## Notifications

The inbox icon at the top right opens your notifications: assignments, comments and mentions, state changes in work
items you follow. Open one to jump to the work item, and **mark it as read**, **snooze** it or **archive** it. The
same events can be sent to you by email; choose which in your [preferences](#your-profile-and-preferences).

![Notifications](assets/user-guide/notifications.png)

## My tasks

**My tasks** is a small app for just your own work, in the app rail. Its page **Today and next** lists:

- **To do now**: your work items that have started and are not done, with their due dates.
- **Waiting on someone**: your work items that wait on somebody else.
- **Someone is waiting on me**: work that is blocked by your work items.
- **To approve**: acceptances waiting for you or your department.
- **Overdue**: what is late.

A **Board** page shows the same work in columns. Everything here is the same data as in Projects, only filtered to you
([lite.md](lite.md), [focus.md](focus.md)).

![My tasks](assets/user-guide/my-tasks.png)

## Approvals, Initiatives and Wiki

These three apps appear in the app rail when a workspace admin has switched them on.

- **Approvals** lists every acceptance (a document or result that must be reviewed and approved in steps) in one
  place, as cards, a list or a board by stage, and opens one as a full page ([approvals-app.md](approvals-app.md),
  [acceptance.md](acceptance.md)).
- **Initiatives** are goals and bodies of work that span several projects, with progress and status updates
  ([initiatives.md](initiatives.md)).
- **Wiki** keeps pages that belong to the whole workspace, in a tree with nesting, next to the pages of your
  projects ([wiki.md](wiki.md)).

## Departments, groups and RACI

A workspace can model the organisation:

- **Groups** are sets of people, nestable up to ten levels, that can be assigned work items as a whole
  ([user-groups.md](user-groups.md)). A **department** is a group of the kind "department"; everybody belongs to at
  most one department ([departments.md](departments.md)).
- **RACI** (when switched on for the workspace and the project) gives each department a role on a work item:
  **Responsible** (does the work and keeps the date), **Approver**, **Consulted** or **Informed**. The roles show on
  the work item and can be exported ([raci.md](raci.md)).

## Your profile and preferences

Click your avatar (top right) and open **Profile**, or go to Settings, then **Profile**.

![Profile settings](assets/user-guide/settings-profile.png)

- **General**: your name, display name, photo and cover image, role and email.
- **Preferences**: your language, theme and email notifications.

![Preferences](assets/user-guide/settings-preferences.png)

Pi-Plane is available in 25 languages, among them English, Polish, German, French, Spanish, Czech, Slovak, Ukrainian,
Belarusian and Japanese. Changing the language applies straight away, including dates and numbers. The **theme** can
follow your system (light or dark) or be fixed. Your profile also has security settings (password), your activity, and API access tokens for developers who want
to connect other tools.

## For workspace admins

Workspace admins get **Settings** in the app rail with the workspace's administration.

![Workspace settings](assets/user-guide/settings-workspace.png)

- **General**: the workspace's name, logo and URL.
- **Members**: invite people by email and set their role (Admin, Member or Guest). Guests have limited access, see
  [Projects](#projects).

![Members](assets/user-guide/settings-members.png)

- **Groups** and **Departments**: see [above](#departments-groups-and-raci).
- **Document libraries**: where documents are stored, SharePoint or Pi-Plane's own storage
  ([document-libraries.md](document-libraries.md)).
- **Features**: one switch for each of **My tasks**, **Approvals**, **Initiatives**, **Wiki** and **RACI**, and the
  **default app per role** (the app admins, members and guests land in) ([workspace-features.md](workspace-features.md)).

![Workspace features](assets/user-guide/settings-features.png)

- **Work item types**, **Work item templates** and **Project templates** shape how work is described and how
  projects start.
- **Exports** and **Webhooks** (developer) move data out of Pi-Plane.

Whoever runs the instance has **God Mode** (the instance admin area) for instance-wide settings: sign-in methods,
email, storage, and which workspace new people join.

## Tips

- Use the command palette instead of the mouse: <kbd>Ctrl</kbd>+<kbd>K</kbd>, then type.
- Drag cards on the board; drag the bars on the timeline to move dates.
- Save the filters you use every Monday as a view.
- Put the date you know in the right field and set the date mode, instead of guessing the other one.
- Mention colleagues with <kbd>@</kbd> in comments to be sure they are notified.
- Press <kbd>G</kbd> then a number to switch between apps.
- Ask a workspace admin if a menu you expect is missing: it may be switched off for the workspace.
