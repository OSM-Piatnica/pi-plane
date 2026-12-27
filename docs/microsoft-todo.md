<!--
Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
SPDX-License-Identifier: AGPL-3.0-only
See the LICENSE file for details.
-->

# Microsoft To Do

Pi-Plane puts each person's work items in their Microsoft To Do, and takes back what they do there: a task ticked off
closes its work item, a due date changed there becomes the work item's date, and a task they add to a Pi-Plane list
becomes a work item. Each person connects their own To Do once, in **Profile settings → Connections → Connect
Microsoft To Do** (the settings window or the settings page); afterwards they are back on the page they started from,
with the settings window open on Connections. Signing in to Pi-Plane does not change.

## What people see

- In To Do, one list per project they have work in: **Pi-Plane · \<project name\>**. Lists can be dragged into a group
  of their own in the To Do app (Microsoft Graph cannot make groups, so Pi-Plane does not); the sync keeps working.
- In each list, a task for every work item **assigned to them**, directly or through a [group](user-groups.md) they
  belong to:
  - title `SER-12 Name of the work item`;
  - the finish date of the work item as the due date (its due date when it has no finish date), and importance from
    its priority (urgent and high are high, low is low). A work item with only a start date has no date in To Do: To
    Do does not show a start date, and shows a task's start date as its due date when it has no due date;
  - in the notes the project, state and priority, and a link that opens the work item.
- A work item in a done state is ticked off. A cancelled one, one that is no longer assigned to them, deleted or
  archived, or one of a project they left, disappears; so does a list left empty.

## Ticking off in To Do

A task ticked off in To Do moves its work item to the project's first state of the **Completed** group (for example
_Done_ or _Gotowe_), as the person who ticked it off: the history and the notifications show them, as if they had
clicked it in Pi-Plane.

Every rule of Pi-Plane still applies:

| When                                                                                        | What happens                                                                                  |
| ------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------- |
| The person may close it                                                                     | The work item is done; the other assignees see it ticked off in their To Do at the next sync. |
| The project's workflow needs an approval for that move                                      | An approval is requested, once. The task stays ticked off while it is pending.                |
| They may not: a guest, a workflow transition they are not allowed, a blocked or parent rule | The task is unticked again in To Do, so it does not say done.                                 |

A work item that several people are assigned to is done as soon as one of them ticks it off. Unticking a task in To Do
changes nothing in Pi-Plane.

## Changing the due date in To Do

A due date set, changed or cleared in To Do goes to the field it came from: the work item's **finish date** when it
has one, otherwise its **due date** ("Termin"). It is changed as the person, with the same rules as ticking off: a guest,
the assignee edit rule or the date rules may refuse it, and To Do then gets Pi-Plane's date back. When the date changed
in both places since the last sync, Pi-Plane's wins. To Do keeps a due date as the start of that day in the person's
time zone; Pi-Plane reads the right day for anyone between UTC-11 and UTC+12, whatever time zone their Pi-Plane
profile has.

## Adding a task in To Do

A task the person adds to a **Pi-Plane · \<project name\>** list becomes a work item of that project, made as them and
assigned to them: its title, its due date as the due date ("Termin"), and a high priority when it has the star (none
otherwise), in the project's default state and work item type. The task then gets the work item's number in its title
and a link, and syncs both ways like the others. A work item is made once per task (`external_source`
`microsoft_todo`).

Only Pi-Plane's lists count: a task in _My Day_, _Tasks_ or a list of their own never reaches Pi-Plane. A task
Pi-Plane does not take (a guest, a rule of the project, one added already ticked off) stays in To Do as it is, is not
tried again, and keeps its list from being removed as empty.

## How it works

Every 2 minutes (Celery beat, `stack_microsoft_todo_syncs`) Pi-Plane syncs each connected person: first it reads the
tasks of their Pi-Plane lists and takes over what they did in To Do (ticks, due dates, new tasks), then it sends what
changed in Pi-Plane. A task is only sent again when what it shows changes. Changes made on either side reach the other
within about 2 minutes. A run for one person never overlaps the previous one (a lock); the interval is set in
`apps/api/plane/celery.py`.

Microsoft does not let an application create To Do tasks on its own (the application permission is not supported for
creating tasks), so Pi-Plane acts as the person, with the delegated permission `Tasks.ReadWrite`. **Connect Microsoft
To Do** sends them to Microsoft (`/auth/microsoft-todo/`, OAuth 2.0 with PKCE); when they come back
(`/auth/microsoft-todo/callback/`) Pi-Plane keeps their refresh token, encrypted (`microsoft_todo_connections`), and
starts the first sync. A token Microsoft no longer accepts (password reset, consent withdrawn, unused for a long time)
marks the connection as needing a new connect; the card in Connections then shows **Connect again**. **Disconnect**
stops the sync; lists already in To Do stay there.

## Turning it on

1. **Microsoft Entra admin center → App registrations → New registration**, single tenant, with the redirect URI
   (platform **Web**) `<your Pi-Plane URL>/auth/microsoft-todo/callback/`, for example
   `https://plane.example.com/auth/microsoft-todo/callback/` (`http://localhost:8000/auth/microsoft-todo/callback/`
   on a local setup).
2. **API permissions → Add a permission → Microsoft Graph → Delegated permissions**: `Tasks.ReadWrite`,
   `offline_access` (and `User.Read`, there by default). Then **Grant admin consent** for the tenant, or send an
   administrator `https://login.microsoftonline.com/<tenant ID>/adminconsent?client_id=<client ID>`. Without the consent
   people are asked for it when they connect, or cannot connect if user consent is not allowed in the tenant.
3. **Certificates & secrets → New client secret**; copy its **Value** (shown once), not its **Secret ID**. With the
   ID, Microsoft refuses every connect (`AADSTS7000215`) and people see "Could not connect".
4. **God mode → Integrations → Microsoft To Do**: the directory (tenant) ID, the application (client) ID and the
   secret, then switch it on. Or set `IS_MICROSOFT_TODO_ENABLED=1`, `MICROSOFT_TODO_TENANT_ID`,
   `MICROSOFT_TODO_CLIENT_ID` and `MICROSOFT_TODO_CLIENT_SECRET` in `apps/api/.env`. The values from `.env` are
   saved to the database when the API first starts, and saved values win: to change one later, change it in God mode.
5. People see **Microsoft To Do** under Profile settings → Connections.

Behind a reverse proxy, the proxy has to pass the original `Host` and `X-Forwarded-Proto: https`: Pi-Plane builds the
redirect URI from them, and Microsoft refuses one that does not match the registered one (`AADSTS50011`). The redirect
URI is the API's own address; the workspace in the page addresses (`/<workspace>/…`) is not part of it.

The API and the worker need outbound HTTPS to `login.microsoftonline.com` and `graph.microsoft.com`. Switching it off
hides the card and stops the sync; what is already in people's To Do stays there.
