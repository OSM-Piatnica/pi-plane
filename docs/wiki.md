# Workspace wiki

The Wiki is a rail app (roadmap G4) with pages that belong to the workspace, not to a project: a tree
with nesting, edited with the same editor and live collaboration as project pages, and next to it a
section that lists the project pages the person may open. A workspace admin switches it on in
Settings, Features (`wiki`); until then the app does not exist for anyone (see
[`workspace-features.md`](./workspace-features.md) and [`app-rail.md`](./app-rail.md)).

## Spike: how pages work in this fork

### Data model

- `Page` (`apps/api/plane/db/models/page.py`) has `workspace`, `owned_by`, `access` (0 public, 1
  private), `parent` (a page tree), `archived_at`, `is_locked`, `sort_order`, `is_global`, and the
  document in `description_binary` (the Yjs state), `description_html` and `description_json`.
- A page belongs to a project through `ProjectPage` (a many-to-many link; one page can be in several
  projects). `PageVersion` holds history; `UserFavorite` favorites.
- `is_global` exists but nothing in the fork's project code sets it for a purpose: the global search
  (`views/search/base.py`) only returns pages with `is_global=True` that also belong to a project of the
  person, and a test fixture sets it on project pages. So it cannot mean "workspace page" on its own.

### Project page API and permissions

- Everything is under `/api/workspaces/:slug/projects/:project_id/pages/...` (`views/page/base.py`).
  `ProjectPagePermission` resolves the page through an **active `ProjectPage` link to the project in the
  URL** and the person's `ProjectMember` role: members and admins write, guests read only their own pages
  unless the project has `guest_view_all_features`; a private page is only the owner's. Every queryset
  joins through `projects`.
- **A page without a project is unreachable there**: no link, so the permission class answers 403 and the
  querysets are empty. Nothing in the project endpoints can be reused as it is for a workspace page; the
  rules (owner or admin archives, owner changes access, lock, archive cascades to descendants, delete
  after archive) are reused by copying the behaviour, and the archive SQL helper is called directly.
- Versions, description, lock, access, archive are all project-scoped URLs. Favorites need a project (the
  favorite machinery resolves the entity through the project), and so do search, recent visits and
  page mentions.

### Live collaboration (`apps/live`)

- The editor opens a Hocuspocus socket with `documentType=project_page` and the workspace slug. On every
  connection the live server asks `GET /api/workspaces/:slug/pages/:id/live-access/` with the person's
  cookie (`views/page/live.py`); the answer carries `project_id` and `read_only`. The server then loads
  and stores the document with the person's cookie through `/api/workspaces/:slug/projects/:project_id/pages/:id/...`
  (`ProjectPageService`).
- **For a page without a project this breaks in two places**: the access check answered 404 (no link),
  and `ProjectPageService` refused to start without a project id.

### What was changed

| Part                           | Change                                                                                                                                                                                                                                                    |
| ------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Definition of a workspace page | `Page.is_global` **and** no active `ProjectPage` link (`plane/utils/wiki.py`). No model change, **no migration**: a page that is moved into a project stops being a workspace page by the link, and project pages that carry `is_global` are not affected |
| API                            | `/api/workspaces/:slug/wiki/...` (below), in `views/page/wiki.py`; a `WikiSwitchedOn` check and `WorkSpaceAdminPermission` (workspace admin or member)                                                                                                    |
| Live access check              | `live.py` answers `{project_id: null, read_only: false}` for a workspace page the person may open, with the wiki switched on                                                                                                                              |
| Live server                    | `ProjectPageService` uses `/api/workspaces/:slug/wiki/` as its base path when the page has no project; `auth.ts` accepts a null project. The document type stays `project_page`                                                                           |
| Images in a page               | `can_bind_asset` (asset upload) accepts a workspace page the person may open; the asset has no project, and its read rule already treats such assets as workspace-level                                                                                   |
| Page versions                  | the background task read `page.description`, a field that does not exist on this fork's `Page` (it is `description_json`), so no version was ever saved; fixed for both kinds of page                                                                     |
| Web                            | a `WorkspacePage` and `WorkspacePageStore` (store type `WORKSPACE`), a `WorkspacePageService`, the app, the sidebar tree; the editor (`PageRoot`) is reused unchanged                                                                                     |

### What does not work for a workspace page (left out)

- **Favorites**: the existing mechanism needs a project; a workspace page cannot be a favorite.
- **Search and the command palette**: global search finds pages through project membership, so workspace
  pages are not found; the rail app lists them in its sidebar instead.
- **Notifications, recent visits and page mentions** are project based and are not produced for workspace
  pages. "Make a copy", the project "Move" control and exports are not offered.
- **Version restore** works as for project pages: the editor puts the old text back and saves it; there is
  no restore endpoint for either kind.
- **Deleted state in live sessions**: archiving or locking is announced to other open editors by the
  editor's own messages, as for project pages.

## Permissions

| Who              | Reads                        | Writes                       | Archive, lock, delete  | Changes access |
| ---------------- | ---------------------------- | ---------------------------- | ---------------------- | -------------- |
| Workspace admin  | public pages and own private | public pages and own private | any page they can open | own pages      |
| Workspace member | public pages and own private | public pages and own private | own pages              | own pages      |
| Workspace guest  | **nothing** (403)            | nothing                      | nothing                | nothing        |

- **Guests have no access.** Pages have no per-page sharing in this fork, so "pages they are given" has no
  meaning; the Wiki is for admins and members, as Initiatives is. The rail app is disabled for guests, the
  endpoints answer 403 and the live access check answers 404 (a project guest who is a workspace member
  still sees the project pages the project rules allow, in the sidebar section).
- A **private** page is visible to its owner only, to everyone else it is as if it did not exist (404, not
  listed, not reachable by the live server). A workspace admin does not see other people's private pages.
- A locked or archived page cannot be edited (the API refuses it; the editor shows it read-only).
- Archive, restore, delete and lock: the owner or a workspace admin. A page must be archived before it is
  deleted; deleting moves its subpages up one level.

## Nesting

`Page.parent` is the tree. The API refuses a parent that is the page itself or one of its own
descendants (a loop), an archived parent, a parent the person cannot see, and a nesting deeper than
`MAX_WIKI_DEPTH` (8; a root page is depth 1), counting the page's own subpages when it is moved. Archiving a
page archives its subpages; restoring a page whose parent is still archived puts it at the top.
Sibling order is `sort_order` (new pages are appended); there is no drag and drop, pages are moved with the
"Move" dialog and added under a page with "New subpage". The pure rules are in `plane/utils/wiki.py` and
`packages/utils/src/wiki.ts` (kept in step by hand; both have tests).

## API

All under `/api/workspaces/:slug/wiki/`, workspace admins and members, wiki switched on.

| Endpoint                         | Methods            | Notes                                                                                                        |
| -------------------------------- | ------------------ | ------------------------------------------------------------------------------------------------------------ |
| `pages/`                         | GET, POST          | GET lists visible pages (flat, with `parent`); `?archived=true` for archived ones                            |
| `pages/:id/`                     | GET, PATCH, DELETE | PATCH: `name`, `parent`, `access` (owner), `color`, `logo_props`, `view_props`, `sort_order`; never the text |
| `pages/:id/archive/`             | POST, DELETE       | archive (with subpages) and restore                                                                          |
| `pages/:id/lock/`                | POST, DELETE       | lock and unlock                                                                                              |
| `pages/:id/access/`              | POST               | owner only                                                                                                   |
| `pages/:id/description/`         | GET, PATCH         | the collaborative document; used by the live server and the editor's fallback                                |
| `pages/:id/versions/[:version]/` | GET                | history                                                                                                      |
| `project-pages/`                 | GET                | the project pages the person may open, grouped by project                                                    |

The project section follows the project page rules (active member of an unarchived project, private pages
for the owner, a project guest only their own pages unless the project shows everything) and lists at most
200 pages per project (`has_more`).

## Web

- Rail app `wiki`, `/:workspaceSlug/wiki` (home), `/wiki/archived`, `/wiki/:pageId`; enabled for admins and
  members when the feature is on. "Switch to Wiki" and `G` + number come from the registry.
- Sidebar: "New page", the workspace page tree (folds kept per workspace in `localStorage`, the path to the
  open page unfolds, a "+" adds a subpage), "Archived pages", then "Project pages" grouped by project (each
  group folded until opened; pages link to the project page in the Projects app).
- Page: breadcrumb, "New subpage" and "Move" above the editor; the editor, toolbar menu (lock, access,
  archive), versions and outline are the project page ones, driven by `WorkspacePage` (the same page
  instance interface as `ProjectPage`, with the permissions of the table above).

## Not verified

Nobody could run the UI or a live collaboration session while this was built. The API has database-backed
contract tests (CI is their first run); the live server change has unit tests of its parts only.
See the scenarios in the pull request.
