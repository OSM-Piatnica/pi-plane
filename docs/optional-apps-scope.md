# Optional apps: scoping a deployment-level "not installed"

Status: scoping only, nothing here is implemented. Written against `origin/preview` at `47bf659662`.

## Question

Today My tasks (`lite`), Approvals, Initiatives and Wiki ship in every build. A workspace admin only
switches them per workspace ([`workspace-features.md`](./workspace-features.md)); the switch hides the
UI and makes the API answer 403, but the code, routes, tables, migrations and strings stay. Can a
deployment choose **not to install** an app, so it has no UI, no routes, no API endpoints, no tables
to maintain and no i18n or bundle weight?

Short answer: partly, and the four apps are very different. Cheap and safe for **Lite** and **Wiki**,
medium for **Initiatives**, and **Approvals** is not really separable because the acceptance engine
sits inside the work item serializers.

## 1. What an app consists of, per layer

Checked by listing `origin/preview`, not by building or running anything.

| Layer               | Lite (`lite`)                                                                                                                                               | Approvals                                                                                                                                     | Initiatives                                                                                                         | Wiki                                                                                                                      |
| ------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------- |
| Web routes          | `apps/web/app/(all)/[workspaceSlug]/(lite)/` (layout, sidebar, 3 pages)                                                                                     | `(approvals)/` (layout, sidebar, 2 pages)                                                                                                     | `(initiatives)/` (layout, sidebar, 3 pages)                                                                         | `(wiki)/` (layout, sidebar, 3 pages)                                                                                      |
| Route table         | `apps/web/app/routes/extended.ts` lists every app's layout and pages by path                                                                                | same                                                                                                                                          | same                                                                                                                | same                                                                                                                      |
| Web components      | `apps/web/components/lite/` (~25 files)                                                                                                                     | `components/approvals/` (~16); also `components/acceptance/choose-approval-dialog.tsx`, `workflow/workflow-approval-banner.tsx`               | `components/initiatives/` (~20); also `components/project/{initiative-chip,initiative-groups}.tsx`, project filters | `components/wiki/` (~7)                                                                                                   |
| Registry            | one entry in `apps/web/components/app-rail/registry.ts`, icon in `registry-icons.ts`, sidebar in `app-sidebar.tsx`, key in `packages/types/src/app-rail.ts` | same                                                                                                                                          | same                                                                                                                | same                                                                                                                      |
| Feature switch      | `WORKSPACE_FEATURES` in `apps/api/plane/utils/workspace_features.py` and `packages/constants/src/workspace-features.ts`                                     | same                                                                                                                                          | same                                                                                                                | same                                                                                                                      |
| API views / urls    | none of its own (reads the work item API); `*_lite.py` tests only                                                                                           | `app/views/workspace/approval.py` (list), `app/views/issue/approval*.py` (acceptance on a work item), `app/urls/approval.py`                  | `app/views/workspace/initiative.py`, routes in `app/urls/workspace.py`, `app/serializers/initiative.py`             | `app/views/page/wiki.py`, routes in `app/urls/page.py`, `app/serializers/wiki.py`, live check in `app/views/page/live.py` |
| Models / migrations | none                                                                                                                                                        | `db/models/approval.py` (7 models), migrations `0170`, `0178`, `0179`, `0180`                                                                 | `db/models/initiative.py` (4 models), migrations `0159`, `0175`                                                     | **no model of its own**: workspace pages are `Page` rows without a `ProjectPage` link (`docs/wiki.md`)                    |
| Logic               | `apps/web` only                                                                                                                                             | `utils/approval/` (engine, hooks, listing, delegation, escalation, notifications...)                                                          | `utils/initiatives.py`, `utils/initiative_metric.py`                                                                | `utils/wiki.py`                                                                                                           |
| Celery              | none                                                                                                                                                        | `bgtasks/approval_escalation_task.py` (beat entry in `plane/celery.py`), `approval_notification_task.py`; both listed in `settings/common.py` | none                                                                                                                | none (live server `apps/live` authorises wiki pages)                                                                      |
| i18n (`en`)         | `lite` in `pi-extensions.json`, plus `app_rail.*`                                                                                                           | `approval` (~230 lines) and `approvals_app` in `pi-extensions.json`                                                                           | `initiatives` (~160 lines) in `pi-extensions.json`                                                                  | `wiki_app` in `pi-extensions.json` and `wiki.json`                                                                        |
| Docs                | `docs/lite.md`                                                                                                                                              | `docs/approvals-app.md`, `docs/acceptance.md`                                                                                                 | `docs/initiatives.md`                                                                                               | `docs/wiki.md`                                                                                                            |
| Tests               | `apps/api/.../tests/contract/api/test_*_lite.py` (these test the public API, see below)                                                                     | 6 contract and 8 unit test files                                                                                                              | 2 contract and 4 unit                                                                                               | 1 contract and 1 unit                                                                                                     |
| Docker/compose/env  | none                                                                                                                                                        | none                                                                                                                                          | none                                                                                                                | none (no env var gates any app today; a grep of compose and `.env.example` files found nothing)                           |

Locale files are shared: 25 locales, each with the same keys, and the app strings sit inside
`pi-extensions.json` next to unrelated strings. `sync:check` requires every locale to have the same
keys, so removing an app's strings means removing them from all 25 files.

Not verified: exact file counts beyond what the listing showed, the bundle size each app adds (never
measured), and anything under `apps/admin` and `apps/space`.

## 2. Couplings that decide what is possible

- **Approvals is not an island.** `apps/api/plane/app/serializers/issue.py` and
  `apps/api/plane/api/serializers/issue.py` import `plane.utils.approval.hooks` and call
  `request_approval` when a work item is created or its state changes (workflow gating, work item kinds
  `approval` and `review`). The models hang off `Issue` (`OneToOne`), `Document` and `DocumentVersion`
  (migration `0166_documents`). The Approvals **app** is only a list and a screen over this; the
  acceptance feature in work items and the workflow engine stay. Removing "the Approvals app" is easy;
  removing acceptance is a change to the core work item path.
- **Initiatives touches Projects.** Project list filters, chips and grouping
  (`components/project/initiative-*.tsx`, `hooks/use-project-initiatives.ts`) read initiatives, and
  `utils/initiatives.py` is called from project listing. Models point at `Workspace`, `Project`, `Issue`.
- **Wiki has no schema of its own** but shares `Page`, `PageVersion`, the editor, `apps/live` and the
  page URLs with project pages. Cheap to remove as an app; there is nothing to drop.
- **Lite has no backend.** Removing it removes only web code. The `*_lite.py` API tests are the public
  API's "lite" serializers, not this app (name clash, not verified in detail).
- **One Django app, one migration chain.** Everything is in `plane.db` (`apps/api/plane/db/migrations`,
  numbered `0159`...`0180`, with gaps at `0162`, `0176`, `0177` which I did not investigate). There is
  no per-feature Django app, so "do not install" cannot mean "leave the app out of `INSTALLED_APPS`" without
  first moving models out.
- **The API keys list is duplicated** in `utils/app_rail.py`, `utils/workspace_default_apps.py` and
  `utils/workspace_features.py` (API) and in `packages/types`, `packages/constants`, `packages/utils`
  (web). Unit tests compare them; any option has to keep them in step or derive them from one place.

## 3. Options

### A. Runtime deployment flag (recommended first step)

One env var, for example `PI_PLANE_DISABLED_APPS=wiki,initiatives` (API) read once at startup and
exposed to the web app through the existing instance config endpoint.

- API: `WORKSPACE_FEATURES` (`utils/workspace_features.py`) already says "known but not available" is
  never reported as enabled and cannot be switched on (400). A deployment-disabled key simply reads as
  not available. That one change already: removes it from `enabled_features`, removes it from the
  admin's Features page and default-app options (`role_default_app_options` goes through
  `enabled_features`), and makes every endpoint that calls `is_workspace_feature_enabled` answer 403.
  Gaps to close: endpoints that do not call it (the acceptance endpoints on a work item; `404` instead of
  `403` if "no routes" is the wording the maintainers want) and `app_rail.py` validation of stored
  `default_app` and `app_rail:<key>` preferences.
- Web: the registry filters the app out; `AppRailAppGuard` already redirects routes. Routes and
  components stay in the bundle.
- Data: nothing is touched. Turning an app off and on loses nothing, the same as the workspace switch.
- Does not meet: "no routes", "no tables", "no i18n or bundle weight". It is a stronger switch, not an
  uninstall. Size: small.

### B. Build-time flag removing web code

Generate `apps/web/app/routes/extended.ts` and the registry from a list of enabled apps (env var read
at build, e.g. `VITE_OPTIONAL_APPS`); excluded apps' routes are not registered so their pages and
components are not reachable, and tree-shaking drops them.

- Works because routes are listed in one file (`extended.ts`) and the registry is a typed record.
- Costs: the Docker image becomes per-configuration (today the release publishes one image set from a
  tag, see the release process), or a build matrix is needed. Types: `TAppRailAppKey` is a union, so
  excluded keys still type-check; shared components (`components/project/initiative-*`, workflow
  banners) need dynamic imports or stubs. i18n stays unless the locale build also takes the list.
- It removes web weight only; API and tables remain, so it needs A as well. Size: medium, plus a CI and
  release matrix decision.

### C. Separate Django apps with their own migrations

Move the Approval and Initiative models to `plane.approvals` / `plane.initiatives`, each with
migrations, listed in `INSTALLED_APPS` by env var; URLs included conditionally.

- This is the only option that really leaves tables out, and the only one that is invasive:
  - models currently use `db.*` labels, `related_name`s used by the Issue serializers and queryset
    annotations; moving a model between apps needs `SeparateDatabaseAndState` migrations to keep
    existing tables and avoid a data copy, and the app label of every FK string changes;
  - the issue serializers and the workflow engine reference approval models, so those call sites need a
    hook registry (an "extension point") that does nothing when the app is absent;
  - `ApprovalVersion` and others FK to `Document` and `DocumentVersion` (`0166_documents`), `Issue`,
    `User`; the Initiative models FK to `Workspace`, `Project`, `Issue`. These FKs point **into** core
    models, which is fine; the danger is the reverse, core code importing app models.
  - a deployment that never installed the app has no tables, but one that did and then removes it keeps
    orphan tables unless an explicit "uninstall" command drops them, and Django cannot unapply
    migrations of an app that is no longer installed.
- Upstream also edits `plane.db`, so a big move raises the merge cost of future upstream ports (see the
  fork's porting notes).
- Size: large, and per app. Wiki has nothing to move; Lite has nothing to move.

### Comparison

| Option                 | UI      | Routes                   | API endpoints | Tables/migrations       | i18n                     | Bundle | Reversible with data     | Size      |
| ---------------------- | ------- | ------------------------ | ------------- | ----------------------- | ------------------------ | ------ | ------------------------ | --------- |
| A runtime flag         | yes     | guard only (UI redirect) | yes (403/404) | no                      | no                       | no     | yes                      | S         |
| B build flag           | yes     | yes                      | no (needs A)  | no                      | partly if locales follow | yes    | yes                      | M         |
| C separate Django apps | via A/B | via A/B                  | yes           | yes (new installs only) | via B                    | via B  | only with a drop command | L per app |

## 4. The hard parts

1. **Migrations and FKs.** With A and B migrations are unchanged: every deployment keeps the tables,
   empty ones cost nothing. For C, `SeparateDatabaseAndState`, the `db` migration chain with its gaps
   and the 25-locale and FK-string churn are the risk. A "fresh install without tables" is feasible only
   for Initiatives (`0159`, `0175`) and Approvals (`0170`, `0178`-`0180`), and Approvals cannot be
   dropped while work items can be of kind `approval` and `review` (acceptance, `docs/acceptance.md`).
   Initiatives has no inbound FKs from other apps found in this check; I did not grep every
   `Initiative` reference in migrations of other models.
2. **Approvals vs Initiatives vs Wiki vs Projects.** No FK was found between Approvals, Initiatives
   and the Wiki models. Initiatives link to `Project` and `Issue` (epics); Approvals link to `Issue`
   and `Document`; Wiki uses `Page`. The coupling is through core: Project list and filters know
   Initiatives; Issue serializers know Approvals. Scope A must also hide those project-side parts
   (`use-project-initiatives.ts` already gates on the feature; `ProjectPage` list sections need a check).
3. **Workspace switch and per-role default apps.** `role_default_app_error` already returns "This app
   is not enabled in the workspace" when the feature is not enabled, and `role_defaults` ignores a
   stored app that cannot be used and keeps the row. Treating a deployment-disabled app as "not
   available" gives the same behaviour for free. `PATCH .../features/` already rejects keys that are not
   available. Stored `default_app` values and `app_rail:*` preferences for a removed key need to read as
   unset, not as errors (`utils/app_rail.py` validates against a fixed tuple).
4. **Admin UI.** The Features page lists `availableFeatures`; a key that is not available is not shown.
   If every key is removed the page is already hidden (`isWorkspaceSettingsItemAvailable`). Instance
   admin (`apps/admin`) needs a read-only line saying which apps this deployment does not have; not
   checked. RACI (`raci`) is a feature too: decide whether it is in scope (it is not an rail app).
5. **Existing deployments with data.** Rule: turning an app off never deletes. Rows stay, the app
   disappears. Turning it back on restores everything. This matches how the per-workspace switch behaves
   (rows kept, "applies again when switched back"). Anything that removes tables (C) needs an explicit,
   separate, confirmed command and a backup note. Notifications and emails that mention an approval
   (`approval-content.ts`, `approval_notification_task`) must not fire for a disabled app: check that the
   beat task `escalate_overdue_approval_steps` tolerates the flag.
6. **Tests and CI matrix.** Today unit tests pin "what ships" (`WORKSPACE_FEATURES as shipped`,
   `TestWorkspaceFeaturesAsShipped`, `app-preferences-and-features.test.ts`). A flag adds a second
   configuration. Minimum: one extra CI job with all optional apps off (API contract tests that expect
   403/404, web registry unit test), not a full cross product. With B each configuration also needs a
   build. Tests of a disabled app must be skipped by marker, not deleted, or the default job loses them.
7. **i18n weight.** Keys live in `pi-extensions.json` for all 25 locales and are required by
   `sync:check`. Only B+ (build-time locale filtering) or splitting these strings into per-app
   namespaces (`lite.json`, `approvals.json`, ...) removes them; a split is a separate refactor and
   touches the `translate` skill workflow.
8. **Docs.** The user guide and the five docs pages mention apps unconditionally; they need a note that
   an app may not be installed.

## 5. Recommendation

Do **A** now for all four apps, as a single instance-level list of "not installed" apps, with the
semantics: _not available_ everywhere (API 404 for workspace endpoints, key not in `enabled_features`,
not on the Features page, not a default-app option, preferences ignored, background tasks skip).
It is small, reversible, loses no data, and matches the structure already in place
(`WORKSPACE_FEATURES` "available" flag). Say plainly that it is "not available", not "not installed":
code, tables and strings are still there.

Then **B only for web weight** if measurement shows it matters (measure first), and **C only for
Initiatives**, only if a deployment truly needs no tables, because it is the one app with its own models
and no ties into the core work item path. Do not attempt C for Approvals before deciding whether
acceptance itself is optional (a product decision, not an engineering one).

## 6. Phased plan

| Phase        | Content                                                                                                                                                                                                                                                                            | Size   |
| ------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------ |
| 0            | Decide the semantics and the name of the env var; measure the web bundle and locale weight of each app (so B is judged on numbers). Audit that every API endpoint of each app checks the feature.                                                                                  | S      |
| 1            | Instance list of unavailable apps in API: `workspace_features.py`, `app_rail.py`, `workspace_default_apps.py`; 404 for workspace endpoints; ignore stored preferences; acceptance endpoints and Celery beat skip; tests with all four off. Expose the list in the instance config. | S to M |
| 2            | Web: registry, `AppRailAppGuard`, Features page, project-side parts (initiative chips and filters, wiki project pages section), command palette; unit tests; CI job with the apps off.                                                                                             | S to M |
| 3            | Docs: one page for operators (env var, what stays, how to turn back on), notes in the five existing pages.                                                                                                                                                                         | S      |
| 4 (optional) | B: generate `extended.ts` and registry from a build list; image or matrix decision.                                                                                                                                                                                                | M      |
| 5 (optional) | C for Initiatives: move models with `SeparateDatabaseAndState`, conditional URLs, drop command. Only on demand.                                                                                                                                                                    | L      |
| 6 (optional) | Split app strings out of `pi-extensions.json` into per-app namespaces.                                                                                                                                                                                                             | M      |

## 7. Open questions for the maintainers

1. Is "not available" (A) enough for the people asking, or is "no tables and no code" a hard
   requirement? Which app motivates it?
2. Is acceptance (work items of kind approval and review, the workflow gate) core, or optional with the
   Approvals app? Today it is wired into the work item serializers.
3. Should a disabled app answer 404 (does not exist) or 403 (as the workspace switch does today)? `docs/approvals-app.md`
   names a 403 code `approvals_switched_off`; whether the web client depends on it was not checked.
4. One image for all deployments (one flag at runtime) or per-configuration images (B)? The release
   publishes from a tag; a matrix multiplies it.
5. Is `raci` in scope, and the Studio prototype's apps outside the rail (acceptance, documents)?
6. Should the per-app strings move out of `pi-extensions.json` first, so that a later build option can
   drop them?
7. What does an operator expect when turning an app off for a deployment with data: hidden, or a
   migration that archives it? (Recommended: hidden, data kept.)

## What was not checked

I read the code and docs at `origin/preview`; I did not build, run the tests, measure bundle size, read
the `apps/admin` and `apps/space` code, or review the migration gaps (`0162`, `0176`, `0177`). Counts of
files are from a path listing. Claims about what an endpoint does when its app is off come from the docs
(`docs/initiatives.md`, `docs/approvals-app.md`) and the `is_workspace_feature_enabled` call sites, not
from running them; the acceptance endpoints under `app/views/issue/approval*.py` were not read for a
feature check.
