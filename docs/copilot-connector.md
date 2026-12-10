<!--
Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
SPDX-License-Identifier: AGPL-3.0-only
See the LICENSE file for details.
-->

# Microsoft 365 Copilot connector

The `copilot-connector` service copies the work items of one workspace into Microsoft Graph, so people can ask Microsoft 365 Copilot about them ("what is assigned to me in project X", "what is the status of …"). Each work item carries a list of who may see it, and Copilot answers each person only from the work items they may see.

The code is in `apps/copilot-connector`; the image is `ghcr.io/osm-piatnica/pi-plane-copilot-connector`, published with the other images.

## What it does

Every `COPILOT_SYNC_INTERVAL_MINUTES` (30 by default) it:

1. checks the connection and its schema in Microsoft Graph, and creates or updates them when they are missing or older than the code (the first time this takes 5–15 minutes);
2. reads every project of the workspace through the public API, with a [bot token](bot-tokens.md);
3. sends the work items that changed since the last run: title, description, state, priority, assignees, author, project, dates and a link to the work item. Once a day it sends everything again. The state and the priority are sent with their names in every language of the Plane UI (see below);
4. removes from Copilot the work items that were deleted in Plane, or whose project was deleted. If an unusually large share would disappear at once, it removes nothing and logs a warning instead.

A failed run (for example a Microsoft outage) is logged and retried on the next one; the service keeps running. Two runs never overlap. The state (which work items were sent, as ids and hashes) is kept in the `copilot_connector_data` volume.

The service calls the API inside the stack (`http://api:8000`), so it needs no certificate and no access through the proxy. Links in Copilot use `WEB_URL`.

### Every language of Plane

Copilot answers in the language of the conversation. So that it names states and priorities exactly as Plane shows them in that language, each work item carries their names in every language of the Plane UI (25 languages), for example:

```
Status: In Progress (pl,pl-x-podlaski: W trakcie; de: In Bearbeitung; es: En progreso; fr: En cours; it: In corso; …)
Priorytet: high (pl,pl-x-podlaski: Wysoki; en: High; de: Hoch; es,it,pt-BR,pt-PT: Alta; fr: Haute; …)
```

A question about "lavori in corso" or "In Bearbeitung" finds the same work items as one about "W trakcie". Custom state names stay as they are in every language. The names are read from the Plane instance once a week (`plane_labels.py`); whatever cannot be read comes from `plane_labels_builtin.json`, generated from `packages/i18n`. `COPILOT_LABEL_LANGUAGES` narrows the list, e.g. `pl,en`.

Only the names Plane itself translates are sent in every language. Everything else stays as it was written:

| Information                                                                   | In every language                                                                                                                                                   |
| ----------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| State and priority                                                            | Yes, exactly as the Plane UI shows them (25 languages)                                                                                                              |
| Title, description, comments                                                  | No, in the language they were written in. Copilot may translate them in its answer, but that is its own translation and searching in another language may miss them |
| Field names in the content (`Projekt:`, `Przypisane do:`, `Termin:`, `Opis:`) | No, in Polish; Copilot understands them and answers in the language of the conversation                                                                             |
| Names of projects, people and labels, custom state names                      | As they are in Plane, which does not translate them either                                                                                                          |
| Dates                                                                         | ISO format (`2026-12-31`); Copilot writes them its own way                                                                                                          |

Translating titles, descriptions and comments would need a translation service during the sync; it is not part of the connector.

## Who sees what

`COPILOT_ACL_TYPE`:

| Value               | A work item is visible to                                                                                                                                                                        |
| ------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `precise` (default) | the people assigned to it, directly or through an assigned group. A work item nobody is assigned to is visible to the **project lead**; in a project without a lead, to nobody (it is not sent). |
| `project`           | every member of the project, as in Plane                                                                                                                                                         |
| `everyone`          | everybody in the company                                                                                                                                                                         |

In every mode the rules of Plane still apply: only active members of the project, a guest only what Plane shows them (without _Guests can view all work items_, only what they created), never a bot. A person is matched to their Microsoft 365 account by email address, so the address in Plane must be their sign-in name (UPN) in Entra ID; the log lists the people it could not match. Copilot does not say "you have no access": work items a person may not see are simply not among their results.

## Turning it on

1. **Entra ID app.** Register an app with the application permissions `ExternalConnection.ReadWrite.OwnedBy`, `ExternalItem.ReadWrite.OwnedBy` and `User.ReadBasic.All` (only the object ID and e-mail of people are read), grant admin consent, and create a client secret.
2. **Bot token.** In God Mode → Bot tokens, create a token for the workspace ([bot tokens](bot-tokens.md)).
3. **plane.env** on the server (next to `compose.yaml`; never commit it):

   ```
   COPILOT_CONNECTOR_REPLICAS=1
   COPILOT_AZURE_TENANT_ID=<tenant id>
   COPILOT_AZURE_CLIENT_ID=<app id>
   COPILOT_AZURE_CLIENT_SECRET=<client secret>
   COPILOT_PLANE_WORKSPACE_SLUG=<workspace slug>
   COPILOT_PLANE_API_TOKEN=<bot token>
   COPILOT_ACL_TYPE=precise
   COPILOT_SYNC_INTERVAL_MINUTES=30
   ```

   Restart the stack (`./swarm.sh restart`, or `docker stack deploy` again).

4. **Microsoft 365 admin center.** Once the connection shows up as ready (Search & intelligence → Data sources), make sure it is included in **Search & intelligence → Customizations → Verticals → All → Manage connector results**, so Copilot uses it.

The server needs outbound HTTPS to `login.microsoftonline.com` and `graph.microsoft.com`.

## Other settings

| Key                             | Meaning                                                                                           | Default                    |
| ------------------------------- | ------------------------------------------------------------------------------------------------- | -------------------------- |
| `COPILOT_GRAPH_CONNECTION_ID`   | Id of the connection in Microsoft Graph (lowercase letters and digits)                            | `piplaneconnector`         |
| `COPILOT_GRAPH_CONNECTION_NAME` | Its name in the Microsoft 365 admin center                                                        | `Pi-Plane Graph Connector` |
| `COPILOT_ICON_URL`              | Icon next to the results in Copilot                                                               | the instance's own icon    |
| `COPILOT_PLANE_API_URL`         | Where the API is called                                                                           | `http://api:8000`          |
| `COPILOT_LABEL_LANGUAGES`       | Languages of the names of states and priorities sent to Copilot (`all` or a list such as `pl,en`) | `all`                      |

## Checking on it

```
docker service logs -f plane_copilot-connector        # Swarm
docker compose logs -f copilot-connector             # Docker Compose
```

Each run ends with `=== przebieg zakonczony, kod 0 ===` (1 when something failed: the lines above say what). To send everything again right away, or to allow a large deletion that the run refused:

```
docker exec -it <container> python sync_service.py --full
docker exec -it <container> python sync_service.py --allow-mass-delete
```

`python plane_graph_diag.py --user <email> --from-plane --limit 3` in the same container shows what Graph holds for a few work items and whether the person is on their access list.

## The MCP server

`apps/copilot-connector/plane_mcp_server.py` answers the same questions live, without copying data, for Copilot agents and other MCP clients. In the stack it is the service `copilot-mcp`, at `<WEB_URL>/mcp` with Entra ID sign-in (see below). In Entra mode it identifies the person by the `oid` of their token and reads their address from Graph (the app needs `User.ReadBasic.All`, as for the sync), never from the address text in the token. Its settings are described at the top of the file.

Names of states and priorities work in every language of the Plane UI (`plane_labels.py`, as for the sync): the filters of `list_work_items` and every change accept "In corso", "In Bearbeitung", "W trakcie" or "In Progress" alike, with or without diacritics, and plain words such as "zrobione" or "pilny". People are found by first and last name in either order, by surname alone, by display name or by e-mail, also without Polish letters, and are shown by their first and last name.

"Me" and "nobody" also work in every language of the Plane UI ("me", "ja", "mnie", "ich", "moi", "я", "我"...; "nikt", "niemand", "никто"...): `list_work_items` with `assignee="me"` lists the person's own work items, including those assigned through a group, `assignee="nikt"` lists work items with neither people nor groups, and assigning accepts the same words. A project member whose name is such a word (for example "Ben", Turkish for "me") is matched as that person.

When a person who sees only their own work items asks about someone else's ("What are Anna's tasks?"), `list_work_items` adds a `note` in the language the assistant passes as `language` (every Plane language; English when unknown): a member is told they have no access to work items not assigned to them, and the project lead is also told they see the unassigned ones. The note comes first in the result, with `note_for_assistant`, an instruction to start the answer with it and not to present the listed work items as all of that person's work items: a smaller model (the default model of Copilot) otherwise skipped a note at the end and answered "Bartek has 1 task". Without `project`, `list_work_items` lists every project the person can see; the note is then given once when it is the same everywhere, and per project when it differs (where the person is the project lead).

The server's messages are in Polish, so every error ends with a note for the assistant to reply in the language of the user's question, and the server instructions say the same. Every tool takes an optional `language` (the language the user writes in); with it the note names that language ("reply to the user in English"), which smaller models follow more reliably. Without it, smaller models answered in Polish to questions asked in English. A member who asks for something only the project lead may do is told who the lead is.

### Changes, always after the person's yes

The server uses two bot tokens from God Mode (see [Bot tokens](bot-tokens.md)):

| Setting             | Bot token                     | Used for                                        |
| ------------------- | ----------------------------- | ----------------------------------------------- |
| `PLANE_API_TOKEN`   | **Read only**                 | reading, when the server does not know who asks |
| `PLANE_WRITE_TOKEN` | **Acts for the person (MCP)** | reading and changing as the signed-in person    |

With `PLANE_WRITE_TOKEN` and `MCP_AUTH_MODE=entra`, every request runs as the person who asks (header `X-Plane-Act-As`): Plane shows them only the work items assigned to them (the project lead also the unassigned ones) and the history shows the person, not a bot. Every change takes two steps that need the person's explicit yes:

| Step 1 (changes nothing, returns a question and a confirmation code)                         | Step 2 (after the person says yes) | Who          |
| -------------------------------------------------------------------------------------------- | ---------------------------------- | ------------ |
| `prepare_work_item_state_change`: the state                                                  | `confirm_work_item_state_change`   | everybody    |
| `prepare_work_item_update`: priority, description, start date and due date                   | `confirm_work_item_change`         | everybody    |
| `prepare_work_item_update`: name, assignees (full list, or people to add / remove)           | `confirm_work_item_change`         | project lead |
| `prepare_work_item_comment`: a comment                                                       | `confirm_work_item_change`         | everybody    |
| `prepare_work_item_create`: a new work item (assigned to the person unless they name others) | `confirm_work_item_change`         | project lead |
| `prepare_work_item_delete`: deleting a work item                                             | `confirm_work_item_change`         | project lead |

The code is valid for 10 minutes, only for the person it was issued to, and only once. A change is refused when the same fields (or, for deleting, the work item) were changed in Plane in the meantime. What only the project lead may do is refused before the person is asked; Plane checks the same rules again when the change is saved. Set `MCP_CONFIRM_SECRET` when more than one instance of the server runs. Without `PLANE_WRITE_TOKEN`, or without Entra sign-in, the server only reads.

### Running it for Copilot Studio

In the Pi-Plane stack the server is the service `copilot-mcp` (the same image as the sync). It starts with the stack, restarts on its own and answers at `<WEB_URL>/mcp` through the bundled proxy, on Plane's own HTTPS address: no tunnel and no extra reverse proxy. Everything below is per installation: never commit the values.

1. **Bot tokens.** In God Mode create a **Read only** and an **Acts for the person (MCP)** bot token for the workspace.
2. **Entra ID app "Pi-Plane MCP".** Under *Expose an API* set the Application ID URI `api://<client-id>` and add the scope `access_as_user`. Add the delegated Microsoft Graph permissions `openid`, `profile`, `offline_access` and `User.Read`, create a client secret, set `"requestedAccessTokenVersion": 2` in the manifest and grant admin consent. The server reads the signed-in person's e-mail with the app of `COPILOT_AZURE_*`, which needs `User.ReadBasic.All` (as for the sync).
3. **`plane.env`**, next to the `COPILOT_*` values of the sync (`COPILOT_AZURE_*`, `COPILOT_PLANE_WORKSPACE_SLUG`, `COPILOT_PLANE_API_TOKEN` = the **Read only** token):

   | Setting                         | Value                                                  |
   | ------------------------------- | ------------------------------------------------------ |
   | `COPILOT_MCP_PLANE_WRITE_TOKEN` | the **Acts for the person (MCP)** token                |
   | `COPILOT_MCP_ENTRA_AUDIENCE`    | `api://<client-id>,<client-id>` of "Pi-Plane MCP"      |
   | `COPILOT_MCP_CONFIRM_SECRET`    | `openssl rand -hex 32`                                 |
   | `COPILOT_MCP_REPLICAS`          | `1`                                                    |

   Then restart the stack. The log of `copilot-mcp` shows `uwierzytelnianie: entra, zmiany: tak` and `Plane: polaczenie i bot token dzialaja`; a wrong workspace or token is reported right there.
4. **Copilot Studio:** *Tools → Add → Model Context Protocol*, URL `<WEB_URL>/mcp`, authentication **OAuth 2.0 (manual)**:

   | Field                  | Value                                                                 |
   | ---------------------- | --------------------------------------------------------------------- |
   | Client ID / secret     | of "Pi-Plane MCP"                                                     |
   | Authorization URL      | `https://login.microsoftonline.com/<tenant-id>/oauth2/v2.0/authorize` |
   | Token URL, Refresh URL | `https://login.microsoftonline.com/<tenant-id>/oauth2/v2.0/token`     |
   | Resource URL           | `api://<client-id>`                                                   |
   | Scopes                 | `api://<client-id>/access_as_user offline_access`                     |

   Add the redirect URL Copilot Studio shows to the app (*Authentication → Web*). `offline_access` and the refresh URL let Copilot renew the sign-in, which Entra issues for about an hour; without them people are asked to connect again every hour. An expired token gets HTTP 401 with `WWW-Authenticate`, which is what makes the client renew it.

Outside the stack (a test through Dev Tunnels), `apps/copilot-connector/start-http.sh` starts the same server from `apps/copilot-connector/.env` (template: `.env.example`): with `MCP_AUTH_MODE=entra` as above (`PLANE_BASE_URL` without a path, `MCP_ENTRA_AUDIENCE`, `MCP_PUBLIC_URL` = the tunnel), otherwise with an API key (`MCP_API_KEY`, header `x-api-key`).

### Trying it locally

To try the server without Entra, for example in MCP Inspector against a local Plane, set `MCP_DEV_ACT_AS` to the e-mail of the person to act for, with `MCP_AUTH_MODE=none`. The server then reads and changes Plane as that person. It works only over stdio or on localhost and refuses to start otherwise; never set it on a server.

```powershell
npx @modelcontextprotocol/inspector -e MCP_DEV_ACT_AS=anna@example.com .venv\Scripts\python.exe plane_mcp_server.py
```
