<!--
Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
SPDX-License-Identifier: AGPL-3.0-only
See the LICENSE file for details.
-->

# Bot tokens

A personal API token sees only the projects its owner belongs to. Integrations that index or answer questions about the whole workspace (for example the Microsoft 365 Copilot connector or an MCP server) need to read every project, without anybody adding a person to all of them.

An instance admin creates such a token in **God Mode → Bot tokens → Create bot token**: choose the workspace, the access, a name, optionally what it is for and an expiry date. The token is shown once; copy it into the settings of the application that uses it.

There are two kinds of bot tokens (**Access**):

| Access                        | For                                                  | Can                                                                                                                                      |
| ----------------------------- | ---------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------- |
| **Read only**                 | the Copilot connector, reports                       | read every project of the workspace                                                                                                      |
| **Acts for the person (MCP)** | the MCP server, so Copilot can do what a person asks | read and change only the person's own work items (the project lead: also the unassigned ones), always as the person named in the request |

## Read-only tokens

- The workspace gets a service account, **Pi-Plane API** (one per workspace; every bot token of the workspace belongs to it). It is a bot: it cannot sign in, and it does not show up in member lists, pickers, notifications or counts.
- The service account is a Member of the workspace and of every project in it, private and archived ones included. A project created later gets it right away.
- With its token the public API (`/api/v1/`, header `X-Api-Key`) returns everything a project member sees: projects, work items, states, assignees, comments, members and the groups (`/groups/?assignable=1&members=1` also lists who belongs to each group).
- **The token is read-only.** Any request other than `GET`, `HEAD` or `OPTIONS` is refused with 403, whatever the endpoint. Personal tokens of people keep working as before.

## Tokens that act for a person (MCP)

With an MCP server, a person asks Copilot "set OSM-12 to Done" or "create a task for me". The server must change Plane **as that person**, not as a bot that can see everything.

- The workspace gets a second bot, **Pi-Plane MCP**. It is not a member of anything: its tokens do nothing on their own.
- Every request with such a token must name a person in the `X-Plane-Act-As` header (their e-mail). The person must be an active member of the workspace. The request then runs **as that person**: Plane checks their permissions as for any of their own requests (projects they belong to, guest rules, only the creator or an admin can delete a work item) and the change shows up in the work item's history as made by them.
- On top of that the token reaches only the person's **own work items**: the ones assigned to them, directly or through a group they belong to. The **project lead** also reaches the work items nobody is assigned to. Other people's work items do not exist for the token: lists leave them out and asking for one answers 404.
- What the person can do with those work items:

  |                                                                            | Everybody | Project lead                                                       |
  | -------------------------------------------------------------------------- | --------- | ------------------------------------------------------------------ |
  | See them and their comments                                                | yes       | yes                                                                |
  | Change state, priority, description, start date and due date               | yes¹      | yes                                                                |
  | Add a comment                                                              | yes       | yes                                                                |
  | Rename, change who they are assigned to (people and groups)                | no        | yes                                                                |
  | Create a work item (name, state, priority, description, dates, assignees)  | no        | yes                                                                |
  | Delete a work item                                                         | no        | yes (Plane still allows it only to the creator or a project admin) |
  | Change labels or any other field, edit or delete comments                  | no        | no                                                                 |

  ¹ Plane's own project roles still apply: a project guest cannot change work items.

  A change of any other field is refused with 403 and the list of allowed fields.

- Besides work items the token reads only what is needed to work with them: projects, states, labels, project and workspace members and groups. Work item links, attachments, activity, relations, sub-items, search and everything else (projects, states, labels, members, settings) are refused with 403, even if the person could do it in Plane. A work item can be expanded only with `assignees`, `state` and `labels`.
- The project lead is the person set as **Lead** in the project's settings.
- The token works only in the workspace it was created for.
- The API activity log records every request, with the `X-Plane-Act-As` header, so it shows who each change was made for.

Whoever holds such a token can act as any member of the workspace. Give it only to a server that checks who the person is: the MCP server identifies the person signed in with Microsoft Entra ID by the `oid` of their token, finds their address through Graph, and sends the address they have in Plane (`MCP_AUTH_MODE=entra`; it refuses to write in any other mode). Plane itself keeps the token to the person's own work items, whatever the MCP server does.

## Who manages bot tokens

Only instance admins (the people who can open God Mode) can create, list and revoke bot tokens, whatever their role in the workspace. God Mode does not accept API tokens, so a bot token cannot be used to create another one. Because a bot token reads every project (or acts for anybody, for MCP), keep the list of instance admins short; the list shows who created each token and when it was last used.

## Managing tokens

The list in God Mode shows, for each token, the workspace, its access, how many projects it reads (read-only tokens), the last four characters, expiry, last use and who created it. The token itself cannot be read back: if it is lost, revoke it and create a new one.

**Revoke** stops the token at once. A token with an expiry date stops working after that day. Revoking the last token leaves the service account in the projects; without a token it can do nothing.

## API

All under the instance admin session, like the rest of God Mode:

| Method   | Path                                  |                                                                                                                                                                                                                         |
| -------- | ------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `GET`    | `/api/instances/service-tokens/`      | the bot tokens, without the token values                                                                                                                                                                                |
| `POST`   | `/api/instances/service-tokens/`      | `{"workspace": "<id or slug>", "access": "read" or "act_as", "label": "...", "description": "...", "expired_at": "2027-01-31"}` (`access` defaults to `read`); the answer carries `token`, the only time it is returned |
| `DELETE` | `/api/instances/service-tokens/<id>/` | revokes the token                                                                                                                                                                                                       |

No database migration is needed: the service account is a user with `is_bot` and `bot_type = SERVICE_ACCOUNT` (`SERVICE_DELEGATE` for the MCP bot), its tokens are ordinary API tokens of type Bot bound to the workspace.
