<!--
Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
SPDX-License-Identifier: AGPL-3.0-only
See the LICENSE file for details.
-->

# Microsoft To Do

Pi-Plane puts each person's work items in their Microsoft To Do, and closes a work item when they tick it off there.
Each person connects their own To Do once, in **Profile settings → Connections → Connect Microsoft To Do**. Signing in
to Pi-Plane does not change.

> [!NOTE]
> Built against the documentation of Microsoft Graph and tested against a fake To Do only. Try it with a few people
> before switching it on for everybody.

## What people see

- In To Do, one list per project they have work in: **Pi-Plane · \<project name\>**. Lists can be dragged into a group
  of their own in the To Do app (Microsoft Graph cannot make groups, so Pi-Plane does not); the sync keeps working.
- In each list, a task for every work item **assigned to them**, directly or through a [group](user-groups.md) they
  belong to:
  - title `SER-12 Name of the work item`;
  - the finish date of the work item as the due date (its due date when it has no finish date), its start date, and
    importance from its priority (urgent and high are high, low is low);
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

## How it works

Every 5 minutes (Celery beat, `stack_microsoft_todo_syncs`) Pi-Plane syncs each connected person: first it reads which
of their tasks were ticked off, then it sends what changed in Pi-Plane. A task is only sent again when what it shows
changes. Changes made in Pi-Plane reach To Do within about 5 minutes.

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
3. **Certificates & secrets → New client secret**; copy its value.
4. **God mode → Integrations → Microsoft To Do**: the directory (tenant) ID, the application (client) ID and the
   secret, then switch it on. Or set `IS_MICROSOFT_TODO_ENABLED=1`, `MICROSOFT_TODO_TENANT_ID`,
   `MICROSOFT_TODO_CLIENT_ID` and `MICROSOFT_TODO_CLIENT_SECRET` in `apps/api/.env` (saved values in God mode win).
5. People see **Microsoft To Do** under Profile settings → Connections.

The API and the worker need outbound HTTPS to `login.microsoftonline.com` and `graph.microsoft.com`. Switching it off
hides the card and stops the sync; what is already in people's To Do stays there.
