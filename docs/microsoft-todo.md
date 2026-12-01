<!--
Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
SPDX-License-Identifier: AGPL-3.0-only
See the LICENSE file for details.
-->

# Microsoft To Do

Pi-Plane puts each person's work items in their Microsoft To Do, and closes a work item when they tick it off there.
Nobody has to set anything up: a person is connected when they sign in to Pi-Plane with Microsoft.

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
creating tasks), so Pi-Plane acts as the person, with the delegated permission `Tasks.ReadWrite`. When the switch is
on, the Microsoft sign-in also asks for `offline_access`, and Pi-Plane keeps the refresh token of the person's last
sign-in, encrypted (`microsoft_todo_connections`). A token Microsoft no longer accepts (password reset, consent
withdrawn, unused for a long time) marks the connection as needing a sign-in; signing in with Microsoft again
reconnects the person.

## Turning it on

1. **Entra admin center**, the app registration used for the Microsoft sign-in ([single sign-on](sso.md)) → **API
   permissions → Add a permission → Microsoft Graph → Delegated permissions**: `Tasks.ReadWrite` and `offline_access`.
   Then **Grant admin consent** for the tenant. Without the consent people are asked for it at sign-in, or cannot sign
   in at all if user consent is not allowed in the tenant.
2. **God mode → Authentication → Microsoft**: switch on **Microsoft To Do** (or set `ENTRA_SYNC_TODO=1`).
3. People are connected the next time they sign in with Microsoft. Anybody already signed in has to sign out and in
   again once.

The worker needs outbound HTTPS to `login.microsoftonline.com` and `graph.microsoft.com`. Switching it off stops the
sync; what is already in people's To Do stays there.
