# Pi-Plane roadmap: acceptance, Lite, RACI and scheduling, work item types, initiatives, navigation

Status: in progress; see the status table below. Written 2026-11-16 against `origin/preview` at `e53f08e243` (latest migration `0156`); brought up to date on 2026-11-23 (latest migration `0159`).
Audience: agents (and people) who will implement this one pull request at a time.

## 0. How to use this plan

- Each workstream (A to G) is split into pull requests with an ID such as `C3`. One agent takes one PR.
- Section 9 gives the order and what can run in parallel.
- Section 10 lists decisions that are still open. Each has a default, and the plan is written for the default. Do not wait for an answer unless the PR says "blocked on decision N".
- Facts about the code were mapped on 2026-11-16 and checked again on 2026-11-23. Check that a file, function or flag still exists before relying on it.

### Status

Updated by every roadmap PR (see "Keeping this plan current" below). Steps not listed have not started.

| Step   | State           | PRs                                                                                                                                                                             | Notes                                                                                                                                                                                                                    |
| ------ | --------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| A1     | merged          | [#473](https://github.com/OSM-Piatnica/pi-plane/pull/473)                                                                                                                       | `0158_issue_type_kind`; removing `is_epic` is [#512](https://github.com/OSM-Piatnica/pi-plane/issues/512)                                                                                                                |
| A2     | merged          | [#541](https://github.com/OSM-Piatnica/pi-plane/pull/541)                                                                                                                       | no project-level icon picker; server-side guards for system-managed types: [#553](https://github.com/OSM-Piatnica/pi-plane/pull/553)                                                                                     |
| A3     | merged          | [#566](https://github.com/OSM-Piatnica/pi-plane/pull/566), [#570](https://github.com/OSM-Piatnica/pi-plane/pull/570)                                                            | `0168_issue_type_description_template`; catalogue in all 25 languages; filter and group by type left to [#565](https://github.com/OSM-Piatnica/pi-plane/issues/565); `docs/work-item-types.md`                           |
| A4     | merged          | [#573](https://github.com/OSM-Piatnica/pi-plane/pull/573)                                                                                                                       | `0173_project_procedure_reference`; properties found by a new `IssueTypeProperty.key`; titles in the language of the person who turns it on; filters without "Not"; `docs/procedure-references.md`                       |
| B2     | merged          | [#479](https://github.com/OSM-Piatnica/pi-plane/pull/479)                                                                                                                       |                                                                                                                                                                                                                          |
| B3     | merged          | [#562](https://github.com/OSM-Piatnica/pi-plane/pull/562)                                                                                                                       | `0166_documents`; native store complete; SharePoint path unverified until B1; `docs/document-store.md`; gaps and deviations: [#569](https://github.com/OSM-Piatnica/pi-plane/issues/569)                                 |
| B4     | merged          | [#567](https://github.com/OSM-Piatnica/pi-plane/pull/567)                                                                                                                       | `0167_project_document_settings`; Graph tested with a fake only; `docs/document-libraries.md`                                                                                                                            |
| B5     | merged          | [#622](https://github.com/OSM-Piatnica/pi-plane/pull/622)                                                                                                                       | Needs no migration. Fake Graph only (B1 not done). Guests keep native attachments only. See docs/document-store.md.; deviations: [#627](https://github.com/OSM-Piatnica/pi-plane/issues/627)                             |
| C1     | merged          | [#572](https://github.com/OSM-Piatnica/pi-plane/pull/572)                                                                                                                       | `0170_approval`; state of approval and review items engine-owned; copies keep type links, not acceptances; `docs/acceptance.md`                                                                                          |
| C2     | merged          | [#564](https://github.com/OSM-Piatnica/pi-plane/pull/564)                                                                                                                       | no migration; pdfjs-dist 6.5.438 (legacy build), no pdf-lib (C3); wired into attachments, not B3 yet; `docs/document-viewer.md`; resizable compare window is [#568](https://github.com/OSM-Piatnica/pi-plane/issues/568) |
| C3     | merged          | [#576](https://github.com/OSM-Piatnica/pi-plane/pull/576)                                                                                                                       | `0172_document_annotation`; PDF versions only, not attachments; no screen opens the viewer yet; pdf-lib 1.17.1; [#589](https://github.com/OSM-Piatnica/pi-plane/issues/589); `docs/annotations.md`                       |
| C4     | merged          | [#594](https://github.com/OSM-Piatnica/pi-plane/pull/594)                                                                                                                       | no migration; panel on work item and peek view, workflow editor, uploader, timeline label; deviations: [#598](https://github.com/OSM-Piatnica/pi-plane/issues/598); `docs/acceptance.md`                                 |
| C5     | merged          | [#592](https://github.com/OSM-Piatnica/pi-plane/pull/592)                                                                                                                       | no migration; inbox and email by event, RACI by role; no webhooks; deviations: [#593](https://github.com/OSM-Piatnica/pi-plane/issues/593); `docs/acceptance.md`                                                         |
| C6     | merged          | [#617](https://github.com/OSM-Piatnica/pi-plane/pull/617)                                                                                                                       | no migration; list API, cards, board, list, CSV, approval page; deviations: [#620](https://github.com/OSM-Piatnica/pi-plane/issues/620); `docs/approvals-app.md`                                                         |
| C8a    | merged          | [#621](https://github.com/OSM-Piatnica/pi-plane/pull/621)                                                                                                                       | `0178_approval_step_delegation`; RACI suggestions; delegation in the department; deviations: [#626](https://github.com/OSM-Piatnica/pi-plane/issues/626)                                                                 |
| C8b    | merged          | [#623](https://github.com/OSM-Piatnica/pi-plane/pull/623)                                                                                                                       | `0179_approval_rejection_reasons`; answers to correction items, withdrawal of a version; see C8; deviations: [#628](https://github.com/OSM-Piatnica/pi-plane/issues/628); `docs/acceptance.md`                           |
| C8c    | merged          | [#625](https://github.com/OSM-Piatnica/pi-plane/pull/625)                                                                                                                       | `0180_approval_step_escalation` (verb only); hourly escalation task; RACI-letter audit, no gap; deviations: [#630](https://github.com/OSM-Piatnica/pi-plane/issues/630); `docs/acceptance.md`                            |
| D1     | merged, changed | [#476](https://github.com/OSM-Piatnica/pi-plane/pull/476)                                                                                                                       | departments are groups; no per-member field (see D1); one department per person is [#508](https://github.com/OSM-Piatnica/pi-plane/issues/508)                                                                           |
| D2     | merged          | [#542](https://github.com/OSM-Piatnica/pi-plane/pull/542)                                                                                                                       | `0163_issue_raci`; gated by the workspace feature `raci` as well as the project switch; `docs/raci.md`                                                                                                                   |
| D3     | merged          | [#563](https://github.com/OSM-Piatnica/pi-plane/pull/563)                                                                                                                       | `0165_raci_notification_setting`; matrix on the Departments page; approval events wait for C; see D3                                                                                                                     |
| D4     | merged          | [#560](https://github.com/OSM-Piatnica/pi-plane/pull/560)                                                                                                                       | no migration; `module_name` bug did not reproduce (see D4); letters of the exporter's language; `docs/raci.md`                                                                                                           |
| D5     | merged          | [#475](https://github.com/OSM-Piatnica/pi-plane/pull/475), [#517](https://github.com/OSM-Piatnica/pi-plane/pull/517), [#519](https://github.com/OSM-Piatnica/pi-plane/pull/519) | no cache, cap 2000; sorting by Float is [#518](https://github.com/OSM-Piatnica/pi-plane/issues/518)                                                                                                                      |
| D6     | merged          | [#539](https://github.com/OSM-Piatnica/pi-plane/pull/539)                                                                                                                       | `0164_project_baselines`; cap 20 per project; the "Variance" list column is [#543](https://github.com/OSM-Piatnica/pi-plane/issues/543); `docs/baselines.md`                                                             |
| D7     | merged          | [#574](https://github.com/OSM-Piatnica/pi-plane/pull/574)                                                                                                                       | `0171_issue_date_mode`; `date_mode` stored, not derived (see D7); forecast view deferred; deviations and what was left out: [#588](https://github.com/OSM-Piatnica/pi-plane/issues/588); `docs/date-modes.md`            |
| D8     | merged          | [#478](https://github.com/OSM-Piatnica/pi-plane/pull/478)                                                                                                                       | `0160_project_reschedule_offer`; the deadline warning came in D8b                                                                                                                                                        |
| D8b    | merged          | [#538](https://github.com/OSM-Piatnica/pi-plane/pull/538)                                                                                                                       | no migration; `deadline_overrun_days` in the shift offer, `docs/working-days.md`                                                                                                                                         |
| D8c    | merged          | [#540](https://github.com/OSM-Piatnica/pi-plane/pull/540)                                                                                                                       | decision 15 taken; schedule analysis still uses a parent's own dates (see D8c)                                                                                                                                           |
| D9     | merged          | [#559](https://github.com/OSM-Piatnica/pi-plane/pull/559)                                                                                                                       | API only, no migration; `to_approve` has the RACI approver only (C1 adds approval steps); web parts are D9b; `docs/focus.md`                                                                                             |
| E1     | merged          | [#575](https://github.com/OSM-Piatnica/pi-plane/pull/575)                                                                                                                       | no migration, no new endpoint; `lite` switch available, every role incl. guests; opens the peek view until E3; `docs/lite.md`                                                                                            |
| E2     | merged          | [#591](https://github.com/OSM-Piatnica/pi-plane/pull/591)                                                                                                                       | no migration, no new endpoint; board of work items assigned directly; quick add with one `blocked_by`; `docs/lite.md`                                                                                                    |
| E3     | merged          | [#595](https://github.com/OSM-Piatnica/pi-plane/pull/595)                                                                                                                       | no migration, no new endpoint; page `/my-tasks/<KEY>-<n>`; reuses the detail's stores and editors; deviations: [#600](https://github.com/OSM-Piatnica/pi-plane/issues/600); `docs/lite.md`                               |
| E4     | merged          | [#596](https://github.com/OSM-Piatnica/pi-plane/pull/596)                                                                                                                       | `0174` table of role defaults; between own default and last used; deviations: [#602](https://github.com/OSM-Piatnica/pi-plane/issues/602); `docs/app-rail.md`                                                            |
| E5     | merged          | [#614](https://github.com/OSM-Piatnica/pi-plane/pull/614)                                                                                                                       | no migration, no API change; phone layout below 768 px; deviations: [#618](https://github.com/OSM-Piatnica/pi-plane/issues/618); `docs/lite.md`                                                                          |
| F1     | merged          | [#472](https://github.com/OSM-Piatnica/pi-plane/pull/472), [#477](https://github.com/OSM-Piatnica/pi-plane/pull/477)                                                            | `0159_initiatives`; `docs/initiatives.md`                                                                                                                                                                                |
| F2     | merged          | [#545](https://github.com/OSM-Piatnica/pi-plane/pull/545)                                                                                                                       | no migration; Initiatives is the first available feature switch; Epic figure `epic_progress`; see F2                                                                                                                     |
| F3     | merged          | [#561](https://github.com/OSM-Piatnica/pi-plane/pull/561)                                                                                                                       | no migration; `initiative_ids` on the project list; a goal in the filter means its initiatives' projects; see F3                                                                                                         |
| F4     | merged          | [#590](https://github.com/OSM-Piatnica/pi-plane/pull/590)                                                                                                                       | no migration, no API change; timeline type `INITIATIVE`; hidden projects counted, never named or dated; see F4                                                                                                           |
| F5     | open            | [#597](https://github.com/OSM-Piatnica/pi-plane/pull/597)                                                                                                                       | `0175_initiative_target_metric`; metric on goals and initiatives, apart from work progress; deviations: [#601](https://github.com/OSM-Piatnica/pi-plane/issues/601); see F5                                              |
| G1     | merged          | [#474](https://github.com/OSM-Piatnica/pi-plane/pull/474)                                                                                                                       | `docs/app-rail.md`                                                                                                                                                                                                       |
| G2, G3 | merged          | [#480](https://github.com/OSM-Piatnica/pi-plane/pull/480)                                                                                                                       | `0161`; nothing visible until a second app or a feature is available; `docs/workspace-features.md`                                                                                                                       |
| G4     | merged          | [#624](https://github.com/OSM-Piatnica/pi-plane/pull/624)                                                                                                                       | `0177` not needed: no model change; `/api/workspaces/:slug/wiki/`; guests have no access; live server change unverified; deviations: [#629](https://github.com/OSM-Piatnica/pi-plane/issues/629); `docs/wiki.md`         |
| G5     | merged          | [#615](https://github.com/OSM-Piatnica/pi-plane/pull/615)                                                                                                                       | no migration; hint kept in `localStorage` per person; `AppEmptyState`; Approvals left as a seam; deviations: [#619](https://github.com/OSM-Piatnica/pi-plane/issues/619); `docs/app-rail.md`                             |

### Keeping this plan current

- A PR that implements a step of this plan updates this file in the same PR: the status table, and the step's text where the PR did something other than the text says (a deviation, a part left out, a part moved to another step). The PR description names the step ID in its title, for example `(D5)`.
- A PR that finds the plan wrong about the code (a field that already exists, a concept the plan misses) corrects the plan in the same PR, or opens an issue and links it from the step, instead of working around it in the PR description only.
- A follow-up PR without its own step (such as #517 and #519 after D5) is listed against the step it continues.
- When a decision in section 10 is taken, the row records the answer and the issue or PR where it was taken.

### Work item dates

The plan refers to these fields of `Issue` (`apps/api/plane/db/models/issue.py`); use them by these meanings and do not add another field for the same thing.

| Field                                                           | Meaning                                                                                      | Who sets it                                    |
| --------------------------------------------------------------- | -------------------------------------------------------------------------------------------- | ---------------------------------------------- |
| `start_date`                                                    | planned start                                                                                | people; date shifting                          |
| `finish_date`                                                   | planned or forecast end of the work; the end of the timeline bar (since `0154`)              | people; date shifting; duration                |
| `duration`                                                      | working days from `start_date` to `finish_date`, inclusive                                   | kept in sync by `utils/work_item_duration*.py` |
| `target_date`                                                   | **due date, the deadline**. Never read or written by duration or date shifting               | people                                         |
| `completed_at`                                                  | actual end; set when the state moves to a completed group                                    | `Issue.save()`                                 |
| `due_date_at_completion`                                        | the due date as it was at completion, so later edits do not change whether the item was late | `Issue.save()`                                 |
| `dates_initialized`, `finish_date_origin`, `target_date_origin` | provenance of the first finish and due dates                                                 | API                                            |

Consequences for this plan: schedules (critical path, baselines, shifting, milestones) work on `start_date` and `finish_date`; "deadline" and "due date" always mean `target_date`; "late" means `finish_date` (planned) or `completed_at` (actual) after `target_date` or `due_date_at_completion`. Cycles have `start_date` and `end_date`, modules `start_date` and `target_date`, initiatives `start_date` and `target_date` (F1); those are periods, not deadlines in the sense above.

### Sources

| Source                                           | Where                                                                                                   | Covers                                                                                                                                                        |
| ------------------------------------------------ | ------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Studio opakowań v5 (packaging artwork prototype) | `...\Downloads\studio-opakowan-workflow-v5` (not in the repository; ask the maintainer for the package) | versions, approval steps with unlock rules, PDF viewer, annotations, XFDF and annotated PDF export                                                            |
| Gantt-RACI-dla-IT 1.0                            | `...\Downloads\Gantt-RACI-dla-IT`                                                                       | SPEC-01 (date shifting, leftovers), SPEC-02 (RACI, departments), SPEC-03 (date modes, external wait), SPEC-04 (procedure references), `MANUAL.md`, known bugs |
| Gantt-RACI-Akceptacja                            | `...\Downloads\Gantt-RACI-Akceptacja`                                                                   | SPEC-05 (file acceptance, OK / NOK rounds), `akceptacja-demo.html`. Secondary to Studio opakowań; see section 4                                               |

The folder `Gantt-RACI-dla-IT/Procedura OSM` is an internal document. Do not commit it or its dataset to the repository; use `Demo/` for fixtures.

### Rules for every PR

- Run `git fetch origin` and branch from `origin/preview`. Open PRs only against `OSM-Piatnica/pi-plane` (`gh pr create --repo OSM-Piatnica/pi-plane`), never upstream.
- Copyright headers: new files get the OSM Piątnica header, modified upstream files keep the Plane header plus the "Modified by" line. A rename is not a modification.
- Migrations live in the `db` app and are numbered in sequence. On 2026-11-26 the latest on `preview` is `0161_workspace_features_default_app`; take the next free number, and check `ls apps/api/plane/db/migrations` and the open PRs first. Parallel PRs will collide: the PR that merges second rebases, renumbers its migration and re-points its dependency at the then-latest one.
- Update this plan in the same PR (see "Keeping this plan current").
- Every feature needs tests: API in `apps/api/plane/tests/{unit,contract/app,contract/api}` (run through `compose-test.yaml`), web in `apps/web/tests/unit` (vitest), pure logic in the package that owns it.
- New strings go to `packages/i18n/src/locales/en/pi-extensions.json` first, then every locale. Use the `translate` skill. Polish is the primary audience.
- Primitives come from `@makeplane/propel`, composites from `@plane/blocks`. Do not bump propel in these PRs.
- Run `pnpm check` and `pnpm doctor` before pushing. Push when a step is complete, not mid-work.
- Each feature PR adds or updates a page in `docs/` (for example `docs/acceptance.md`, `docs/raci.md`).
- Attribution requested by the prototype author (see decision 9): PRs based on the Gantt-RACI packages carry the sentence "Based on the Gantt-RACI prototype and SPEC-0x by Paweł Niklewicz" in the PR description, and this trailer at the end of each commit message, after a blank line, next to any other trailers. It uses his GitHub account ([Nikpl1](https://github.com/Nikpl1)) through its `noreply` address, so GitHub credits the account without a work email appearing in history:

  ```
  Co-authored-by: Paweł Niklewicz <349763597+Nikpl1@users.noreply.github.com>
  ```

## 1. Overview

| Request                                                 | Workstream | Core idea                                                                                                                              |
| ------------------------------------------------------- | ---------- | -------------------------------------------------------------------------------------------------------------------------------------- |
| 4. Specialised work item types                          | A          | `IssueType.kind` separates behaviour from naming; Epic becomes one kind among several                                                  |
| 1. SharePoint hosting                                   | B          | Document store abstraction with a SharePoint (Microsoft Graph, app-only) backend and a native backend                                  |
| 1. Acceptance and commenting on files                   | C          | "Acceptance" work item with approval steps as "Review" sub-items, immutable versions, viewer with annotations; follows Studio opakowań |
| 3. RACI, critical path, baselines, next tasks, blockers | D          | Departments on user groups, RACI per work item, schedule analysis service, baselines, focus endpoint                                   |
| 2. Lite canvas                                          | E          | A separate "My tasks" app built on the focus endpoint                                                                                  |
| 5. Initiatives and goals                                | F          | Workspace-level Goal → Initiative → Project hierarchy with progress roll-up                                                            |
| 6. Switching between modes                              | G          | The existing app rail becomes the switcher: Projects, My tasks, Approvals, Initiatives, Wiki                                           |

Three shared building blocks carry most of the plan:

1. **Type kinds (A1).** Acceptance and Review items are work items with special behaviour. That needs a general way to say "this type behaves specially", which is also the answer to request 4.
2. **Departments as user groups (D1).** The fork already has `UserGroup` with hierarchy, SSO sync (including an Entra "department" source) and group assignees. RACI and reviewer suggestions build on that instead of a new department dictionary.
3. **App rail registry (G1).** The rail (`apps/web/components/app-rail/app-rail-hoc.tsx`) has one item today. Lite, Approvals, Initiatives and Wiki each register an app there.

## 2. Workstream A: work item types (request 4)

### Concept

Today a type has `is_epic`, `is_default`, `level`, custom properties (`IssueTypeProperty`, `IssuePropertyValue`) and a workspace settings page (`settings/(workspace)/work-item-types/`). What is missing is a way to attach behaviour to a type without adding a boolean per feature.

Split a type into two things:

- **Kind**: what the system does with it. A fixed enum, set by code, not editable by users.
- **Everything else**: name, icon, properties, default template. Editable. "Bug", "Story", "Change request" are ordinary types of kind `standard` that differ only in name, icon, properties and template.

| Kind        | Level | Behaviour                                                                                                                                                             |
| ----------- | ----- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `standard`  | 0     | no special behaviour; any number of user-defined types                                                                                                                |
| `epic`      | 1     | current Epic rules: no parent, excluded from module and cycle progress                                                                                                |
| `milestone` | 0     | a point in the schedule: start date equals finish date; diamond on the timeline; the due date stays a separate, optional deadline; RACI validator expects an approver |
| `approval`  | 0     | owns an `Approval` record (workstream C); state is driven by the acceptance engine                                                                                    |
| `review`    | -1    | one approval step; only as a child of an `approval` item; one approver; state is driven by the engine                                                                 |

Rules that follow from kind:

- Hierarchy: a child's level must be lower than or equal to the parent's, `epic` has no parent, `review` must have an `approval` parent. This generalises `utils/work_item_hierarchy.py:validate_work_item_parent`.
- System-managed kinds (`approval`, `review`): users cannot change the type of an existing item to or from these kinds, and cannot set the state by hand; the API rejects it with a clear error code.
- Progress: `IssueProgressManager` keeps excluding Epics and also excludes `review` items, so one acceptance counts once.
- One type per system kind per workspace (`epic`, `milestone`, `approval`, `review`), created on demand, the same way `ensure_project_epic_type` works today.

### PRs

**A1. `IssueType.kind` (API). Size M. Merged: #473.**

- Migration: add `kind` (`CharField`, choices above, default `standard`, indexed). Data migration sets `kind="epic"` where `is_epic` is true.
- Keep `is_epic` as a stored field for compatibility with upstream code and the public API; keep it in sync in `IssueType.save()` and add a check constraint `is_epic = (kind = 'epic')`. Removing the field is tracked in [#512](https://github.com/OSM-Piatnica/pi-plane/issues/512).
- Replace direct `is_epic` reads in fork code with `kind` where the code is ours (`utils/project_issue_types.py`, `utils/work_item_hierarchy.py`, `utils/epic_progress.py`); leave upstream call sites alone.
- Generalise `ensure_project_epic_type` into `ensure_project_kind_type(project, kind)`; the Epics endpoint keeps its URL and behaviour.
- Serializers expose `kind` read-only. `issue_type_assignment_error` rejects switching into or out of system-managed kinds.
- Tests: migration data test, hierarchy matrix (every parent kind against every child kind), existing Epic contract tests stay green.

**A2. Kinds in the web app. Size M. Merged: [#541](https://github.com/OSM-Piatnica/pi-plane/pull/541).**

- `packages/types`: `TIssueTypeKind`; helper `isSystemManagedKind`.
- Type select (`components/issues/issue-modal/issue-type-select.tsx`) and switcher (`issue-details/issue-type-switcher.tsx`) hide system-managed kinds unless the caller asks for them.
- Workspace type settings show kind as a read-only badge; system types can be renamed and re-iconed but not deleted while in use.
- Replace `workItem.is_epic` checks in fork-owned components with a `kind` helper.
- Remove or wire up the unused `store/issue/epic/*` stub only if it is in the way; otherwise leave it.
- Bulk assign must keep system-managed kinds linked, like Epic types. `ProjectIssueTypeBulkAssignEndpoint` sets the whole list of a project's types, so today it unlinks an approval or review type that the list leaves out (only Epic types are kept, #460 and A1). The project type list in the web app (`components/settings/project/content/issue-types-control.tsx`) must not offer these kinds for unticking, and the endpoint must keep their links, as it does for Epic types; the acceptance engine (C1) links them through `ensure_project_kind_type`.
- Type icon, left over from the Epics port (#485 shows the icon of the type before the identifier of a work item, keyed on `is_epic`). Hangar's version went further; A2 takes the rest:
  - Built-in marks by kind. `getWorkItemTypeMarkKind` (`apps/web/helpers/work-item-type-mark.ts`) picks the mark of a type without a logo by `is_epic` (Epic mark, else a general one). Move it onto `kind`, with a built-in mark for each of epic, milestone, approval and review. Do not add a `system_key` for this, as Hangar did: `kind` is that key here.
  - `IssueTypeIdentifier` (`components/issues/issue-details/issue-identifier.tsx`) is still a name chip, used in a few modals (draft block, existing work items modal, relations). Hangar made it an icon with a tooltip. Make it use the same mark component as the identifier, so one component draws a type everywhere.
  - Icon picker on the project's type page. Hangar let project admins pick the icon in the project-level type settings; here the picker exists only in workspace type settings (`work-item-types/page.tsx`). The project type list (`components/settings/project/content/issue-types-control.tsx`) can offer it too. A type is shared by every project of the workspace, so the picker there changes the icon everywhere: say so in the UI, or leave it to workspace admins.
- As done: helpers `getIssueTypeKind`, `isSystemManagedKind`, `isSystemManagedType`, `isEpicKind` live in `packages/utils` (`work-item/type-kind.ts`) and fall back to `is_epic` when `kind` is missing. The bulk assignment endpoint keeps system-managed links, ignores system-managed ids in the list and never makes such a type the default. The icon picker stays with workspace admins: a project admin may not be a workspace member who can edit types, and a change there would reach every project. Workspace type settings switch off **Remove** and **Active** for a system-managed type. The server refuses the same since [#553](https://github.com/OSM-Piatnica/pi-plane/pull/553) ([#552](https://github.com/OSM-Piatnica/pi-plane/issues/552)): deleting or deactivating such a type, linking or unlinking it by hand (single link endpoint, the type form's project list) and making it a project's default answer `400` with `WORK_ITEM_TYPE_SYSTEM_MANAGED`; a project template entry with its name is skipped. Duplicating a project still copies its links to these types; C1 keeps that (see C1). The `is_epic` reads left in upstream files are reads of the work item, not of the type, and stay. `store/issue/epic/*` was not in the way and stays.

**A3. Type catalogue and per-type templates. Size M. Merged: [#566](https://github.com/OSM-Piatnica/pi-plane/pull/566); follow-up [#570](https://github.com/OSM-Piatnica/pi-plane/pull/570).**

- Seed command and "Add from catalogue" button in workspace type settings: Task (default), Bug, Story, Change request, Milestone. Each catalogue entry brings an icon, a description template and suggested properties (Bug: severity, environment, steps to reproduce; Change request: reason, impact).
- Icons of the catalogue entries and of the system types must pass the logo validation of #485: `{"in_use": "icon", "icon": {"name", "color", "background_color"}}` or `{"in_use": "emoji", "emoji": {"value"}}`, short text only. A catalogue of types with icons is this PR; the picker and the marks are A2.
- New nullable `IssueType.description_template` (HTML). The create modal pre-fills the description when the type is chosen and the description is empty.
- Filters and Group by "Type" on list, board and timeline if not already complete (check `components/issues/filters/issue-types.tsx`).
- Milestone behaviour: the serializer forces `start_date = finish_date` (duration 1; when only one of the two is sent, the other follows it); `target_date` is not touched and stays the milestone's deadline. The timeline renders a diamond at `finish_date`, red when it is after `target_date`.
- As done: the catalogue (`utils/issue_type_catalogue.py`) is served by `GET`/`POST /api/workspaces/<slug>/issue-types/catalogue/` and the command `seed_work_item_type_catalogue`; its texts are in English and Polish (other languages get English), since type names are stored data, not UI strings. Custom properties already existed (`IssueTypeProperty`, `0125`), so the suggested properties are created with the type. Task becomes the workspace's default type only when it has none. A standard entry is skipped when a type with its name (in either language) exists. The Milestone entry goes through `workspace_kind_type` (which now takes a name and defaults for a new type), so it is the one milestone type that `ensure_project_kind_type` links; an existing milestone type is adopted and only its empty icon, description and template are filled in. The template is edited with the rich text editor in the type form (images off) and sanitised like a description; the create form replaces an untouched template when the type changes, never text a person wrote. The milestone rule (`utils/milestone_dates.py`) runs in the app, public API and draft serializers, in the timeline's date endpoint (`issue-dates`) and in the activity log; a type change to a milestone collapses the dates onto the finish. Date shifting (`utils/issue_reschedule.py`: `follow`, `_move_to`) already keeps a one-day item at one day; tests pin it. On the timeline a milestone moves but does not resize; the detail and create forms preview the rule (`getMilestoneDateChange`). Other date editors (list and spreadsheet columns) show the server's result after a refetch. Type logos in selects, filters and the activity now render as Material icons, as the picker stores them (they rendered nothing before). Left out: filters and Group by Type on list, board and timeline do not exist yet (only the sub-work-item filter has one); tracked in [#565](https://github.com/OSM-Piatnica/pi-plane/issues/565).
- Follow-up [#570](https://github.com/OSM-Piatnica/pi-plane/pull/570): the catalogue is in all 25 languages of the app (one JSON file per language in `utils/issue_type_catalogue_locales/`, `pl-x-podlaski` uses Polish, unit tests hold every file to the English structure and keep names distinct across entries), and Task is no longer made the workspace's default type: the workspace flag was copied onto new project links, so each project chooses its default type itself.

**A4. Procedure references as properties (SPEC-04). Size S.**

- No new columns. Seed two text properties on the default type of a project when the project turns on "Procedure references": `procedure_ref` ("Punkt procedury") and `form_ref` ("Formularz").
- Show `form_ref` as a chip next to the name in list rows and timeline rows; add a filter by property value if the filter system does not support custom properties yet (check `rich_filters`).
- Project gets `procedure_version` and `procedure_url` (two nullable fields, shown in the project header).
- Check that project duplication (`docs/duplicating-projects.md`) copies property values; add a test.
- As built (see `docs/procedure-references.md`): one new column after all, the read-only `IssueTypeProperty.key` (`0173_project_procedure_reference`, which also adds `is_procedure_reference_enabled`, `procedure_version` and `procedure_url` to the project). Without a key the feature could not find its properties after an admin renamed them. The switch is a project field, saved through the project serializer. It needs work item types and a default type (`PROCEDURE_REFERENCES_NEED_DEFAULT_TYPE`). The titles are written once, in the profile language of the person who turns the switch on (all 25 languages, English otherwise), so "Punkt procedury" / "Formularz" is the Polish case of the plan's titles. An existing keyless text property with one of these titles is adopted rather than duplicated. `procedure_url` accepts http(s) only (server and form). The rich filters did not support custom properties, so `procedure_ref` and `form_ref` got their own filters (API `__in` lookups, web configs offering the values that occur in the project). "Not" is not offered because the API cannot negate them. A new endpoint `procedure-references/` feeds the chips with one request per project. Duplication already copied property values with work items; it now also copies the switch, version and link, and a contract test covers both.

## 3. Workstream B: SharePoint and the document store (request 1)

### Design

**Access model: app-only, least privilege.** One Entra app registration with the application permission `Sites.Selected`, granted by a SharePoint admin to the specific site or sites Pi-Plane may use. Pi-Plane authenticates with client credentials and mediates every read and write after its own permission checks.

Why not per-user (delegated) tokens: the SSO flow deliberately stores no provider tokens (`docs/sso.md`), reviewers may sign in by other means, and background jobs (reminders, checksum verification) need access without a user present. The cost is that SharePoint's own per-user permissions are not applied to access through Pi-Plane; project membership is the gate. See decision 4.

**Configuration.**

- Instance level (God Mode, `InstanceConfiguration`, encrypted): `SHAREPOINT_TENANT_ID`, `SHAREPOINT_CLIENT_ID`, `SHAREPOINT_CLIENT_SECRET` (certificate later), `SHAREPOINT_MAX_FILE_SIZE` (default 500 MB, independent of `FILE_SIZE_LIMIT`), `IS_SHAREPOINT_ENABLED`. Follow the GitHub provider example end to end: `utils/instance_config_variables/core.py`, `apps/admin/app/(all)/(dashboard)/authentication/github/`.
- Workspace level: `DocumentLibrary` (workspace, provider, `site_id`, `drive_id`, `root_path`, `web_url`, `is_default`). A workspace admin pastes a site URL; the API resolves it through Graph and stores the IDs.
- Project level: optional override of library and folder. Default folder layout: `{root_path}/{PROJECT_IDENTIFIER}/{PROJECT_IDENTIFIER}-{sequence_id}/`.

**Abstraction.** A `DocumentStore` protocol with two implementations, so development, CI and instances without SharePoint work unchanged:

| Operation                      | SharePoint (Graph)                                                    | Native (existing S3 / Azure storage)    |
| ------------------------------ | --------------------------------------------------------------------- | --------------------------------------- |
| `begin_upload`                 | `createUploadSession` on the target path, returns the upload URL      | presigned POST, as attachments do today |
| `finish_upload`                | read back driveItem: `id`, `eTag`, current version ID, size, `webUrl` | mark uploaded, read metadata            |
| `download_url`                 | short-lived `@microsoft.graph.downloadUrl`                            | presigned GET, inline                   |
| `thumbnail_url`                | `/thumbnails`                                                         | none in v1 (client renders page 1)      |
| `list_versions`, `get_version` | `/versions`                                                           | one object per version                  |
| `delete`                       | not exposed in v1                                                     | existing delete                         |

**Models** (new, not `FileAsset`, whose `asset` FileField and `asset_url` assume our own bucket):

- `Document`: workspace, project, issue (nullable), name, mime type, provider, `external_drive_id`, `external_item_id`, `web_url`, created_by.
- `DocumentVersion`: document, `number` (1, 2, ...), `external_version_id`, `etag`, size, `sha256`, `checksum_status` (pending, verified, mismatch), uploaded_by, uploaded_at. Unique (document, number). Rows are never updated or deleted by users.

**Versions and immutability.** One SharePoint file per logical document; each upload through Pi-Plane creates a new SharePoint version, and Pi-Plane records the version ID. The browser computes SHA-256 during upload (WebCrypto); a Celery task downloads the stored version and verifies it. SharePoint users can still edit the file directly, so:

- when a version is added and when a file is opened, compare the stored `etag` with the live one;
- if they differ, show "File changed in SharePoint" and let the owner adopt the change as a new version;
- a version whose checksum no longer matches is flagged, never silently served.

**Client access.** The browser uploads straight to the Graph upload session URL in chunks and downloads from the pre-authenticated download URL, the same pattern the attachment endpoints use (API issues a URL, then redirects or returns it). B1 must confirm with a real tenant that both work cross-origin from the Pi-Plane origin; if either does not, fall back to a streaming proxy endpoint in the API with range support. The rest of the plan does not depend on which path wins.

**Dependencies.** No MSAL: client-credentials token requests are one POST. Use `httpx` (a test-only dependency until B2; B2 makes it a runtime dependency, decision 16), cache the token in Redis until shortly before expiry, and put all Graph calls in one module with retry on 429 and 503 honouring `Retry-After`. There is prior Graph code to follow in `authentication/provider/oidc/groups.py`.

### PRs

**B1. Spike: Graph access from a test tenant. Size S. No merge to preview required.**

- Prove: token with `Sites.Selected`, resolve site and drive, upload session from the browser (CORS), download URL fetched by `fetch()` in the browser (CORS, range requests), thumbnails, version list, eTag behaviour after a direct edit in SharePoint.
- Output: a short note in the PR for B2 with what worked, and the chosen path (direct or proxy).
- Needs a test site and app registration from the user (decision 4).

**B2. Graph client and instance configuration. Size M. Open: #479.**

- `apps/api/plane/utils/sharepoint/{client.py,errors.py}`; config variables; God Mode page "Integrations → SharePoint" with a "Test connection" button.
- Tests with a fake Graph transport (`httpx.MockTransport`); no network in CI.

**B3. Document store and models. Size L.**

- `apps/api/plane/utils/document_store/{base.py,sharepoint.py,native.py}`; models and migration; endpoints under `workspaces/<slug>/projects/<pid>/documents/` (begin upload, finish upload, list, versions, download redirect, thumbnail redirect).
- Permissions: project members; guests follow `FileAsset.is_project_accessible_to` rules.
- Checksum verification task in `bgtasks/`.
- Contract tests run against the native store; unit tests cover the SharePoint store with the fake transport.
- As built (see `docs/document-store.md`):
  - **The SharePoint path is unverified until B1.** It assumes the plan's default (the browser talks to Graph's upload session and download URLs directly); the store interface has an upload target kind `proxy` and an `open_stream` reader reserved for the proxy fallback, which is not built.
  - Also in `document_store/`: `service.py` (store choice, numbering, adopting). Migration `0166_documents` (`DocumentLibrary`, `Document`, `DocumentVersion`); the version also has `content_tag` (Graph's `cTag`, compared before the eTag so a rename is not a change of content), `storage_key`, `source` (upload or adopted), `upload_id`, `mime_type`, `checksum_checked_at`.
  - No upload table: beginning an upload returns a signed token, and finishing records the document and version, so abandoned uploads leave no rows. The browser's SHA-256 is required when finishing.
  - Added beyond the list: document detail with `changed_externally`, `adopt` (record a change made in SharePoint as a version), and a refusal of downloads of a `mismatch` version without `accept_mismatch=true`.
  - Guests read only (restricted guests: project documents and those of their own work items); uploads by admins and members within the work item edit rule. A new version must keep the document's MIME type.
  - Left out: delete (not exposed for either store), the project-level library override (B4, with its UI), thumbnails for the native store, extra MIME types for AI, PSD and similar (the attachment list applies).
  - The gaps and the deviations to confirm are tracked in [#569](https://github.com/OSM-Piatnica/pi-plane/issues/569).

**B4. Workspace and project settings UI. Size M.**

- Workspace settings "Document libraries": add by site URL, pick drive, root folder, default.
- Project settings: library and folder override; link "Open folder in SharePoint".
- As built (see `docs/document-libraries.md`):
  - Builds on B3 (#562). Migration `0167_project_document_settings` (`ProjectDocumentSettings`: `store` workspace, native or sharepoint, `library`, `folder`). Endpoints `document-libraries/` (list, `sites/` look-up, add, edit, remove, `default/`) and `projects/<id>/document-settings/` (get, put, `folder/`).
  - Pi-Plane storage is listed as a library and can be the default (no SharePoint library is the default). A project can also choose Pi-Plane storage.
  - The project folder replaces `{PROJECT}` under the library's root folder; a work item's folder `{PROJECT}-{n}` stays inside it. Existing documents never move.
  - Removing a library sends projects that chose it back to the workspace default; its documents stay reachable.
  - "Open folder in SharePoint" asks Graph for the folder; until the first upload creates it, the link opens the library's root folder.
  - Graph calls are tested with a fake transport only (B1 not done).

**B5. SharePoint files as ordinary attachments (optional, after C). Size M.**

- "Upload to SharePoint" and "Link existing SharePoint file" in the attachment section of any work item, listed next to native attachments with a SharePoint badge and the viewer from C2.
- As built (see `docs/document-store.md`, "SharePoint files as attachments"):
  - **No migration.** A SharePoint attachment is a `FileAsset` row (`ISSUE_ATTACHMENT`, uploaded, no object in the bucket) with `external_source = "pi_plane_document"` and `external_id` = the `Document` ID. So the attachment list, `attachment_count` and the activity feed count it with no change, and the list answers both kinds with `source` (`native` or `sharepoint`), `document_id`, `document_version`, `web_url` and `checksum_status`. The public API (`/api/v1`) leaves these rows out.
  - Endpoints under `.../issues/<id>/document-attachments/`: `target/` (is it offered, and why not), ``(finish an upload and attach),`browse/?path=`, `link/` (`{path}`or`{url}`). The upload begins with the existing `documents/uploads/`plus`"provider": "sharepoint"`, which refuses instead of falling back to Pi-Plane storage.
  - Linking records the file as it is (version 1, source `adopted`, checksum left to the background check) and copies nothing. Paths are relative to the library's root folder and checked name by name; a pasted address must be on the library's host below its root folder; sharing links are refused; nothing outside the library is requested.
  - Removing an attachment removes the `FileAsset` row only. The `Document`, its versions and the SharePoint file stay (B3 has no delete); linking the file again reuses the document.
  - Web: "Upload to SharePoint" (the C4 uploader, now generic over what finishing answers) and "Link SharePoint file" above the attachment list; a SharePoint badge with the version, "Open in SharePoint" and "Take over changes from SharePoint" (adopt) in the row menu; PDFs open in `DocumentVersionViewer` with remarks on the latest version.
  - **Left out**: guests (no SharePoint actions; documents are not uploaded by guests in B3), the intake (inbox) attachment screen, a live "changed in SharePoint" mark in the list (one Graph call per row), files whose names SharePoint allows but the client refuses (`#`, `%`), SharePoint attachments in the public API, epics.
  - Graph calls and the browser reaching SharePoint (CORS) are unverified until B1.
  - The deviations and the parts left out are tracked in [#627](https://github.com/OSM-Piatnica/pi-plane/issues/627).

## 4. Workstream C: acceptance and file review (request 1)

### Which prototype decides

**Studio opakowań v5 is the reference.** Its behaviour is implemented as described in its README and `dist/workflow.js`. Where it and SPEC-05 differ, Studio wins. Ideas that exist only in SPEC-05 are collected in PR C8 as optional extensions, each needing explicit approval before work starts.

| Topic          | Implemented (Studio)                                                                                | SPEC-05 variant, not implemented by default          |
| -------------- | --------------------------------------------------------------------------------------------------- | ---------------------------------------------------- |
| Unit of review | artwork version; each version keeps its own copy of the workflow and its decisions                  | round                                                |
| Approvers      | named steps: name, approver, due date, order                                                        | flat list of reviewers with one deadline             |
| Order          | per step: sequential (default), after selected steps, always available                              | all in parallel                                      |
| Rejection      | one "Request corrections" action on the version; approvals pause until a new version is added       | NOK per reviewer; the round waits for every decision |
| New version    | per-step "restart after new version" (default on); with it off, a finished approval is carried over | owner picks who reviews the next round               |
| Files          | one artwork per acceptance, in successive versions                                                  | several files per round                              |
| Remarks        | comments and annotations on the version, resolve and reopen                                         | NOK reason with owner's "fixed / explained" answer   |

The user's "acceptance block with reviews as sub-items" maps directly: the Acceptance work item is the Studio project, and each approval step is a sub-item of kind `review` assigned to the approver. A step is then a real work item with an assignee, a due date, the existing due-date reminders, a place on the timeline and in "My tasks".

### Behaviour (from the Studio README)

- **Workflow.** An Acceptance item has at least one step. Steps can be added, reordered and removed. Each step has a name, an approver, a due date, an unlock rule and a "restart after new version" switch. A bulk switch turns restart on or off for all steps. A new Acceptance item starts with one step assigned to the owner.
- **Unlock rules.**
  - Sequential: available after all earlier steps.
  - After selected steps: available once every chosen step is approved; no chosen steps means available from the start; steps with the same conditions unlock together.
  - Always available: can be approved at once, and is still required for completion.
- **Validation.** The configuration is rejected if the rules form a cycle or point at a step that no longer exists. A step that others depend on cannot be removed until those dependencies are removed.
- **Approving.** Every unlocked step has "Approve"; "Choose approval" lists all currently available steps. Conditions are checked again when the decision is saved. Approvals are possible only on the latest version. All steps are required; when all are approved the version is approved and the Acceptance item completes.
- **Requesting corrections.** One action on the latest version. It pauses all approvals until a new version is uploaded. Who may do it and whether a comment is required is not defined by the prototype (it has no accounts); see decision 2.
- **New version.** Steps with restart on need approval again. A step with restart off keeps its approval if its name, approver and unlock conditions are unchanged; the carried decision shows author, date and the version it was given on. Unfinished steps always need approval.
- **Changing the workflow of an existing item.** Changing order, names, approvers or unlock conditions resets approvals of the latest version. Changing due dates or restart switches keeps them. Older versions keep their own configuration and decisions and are read-only.
- **Versions.** Immutable and numbered, each with thumbnail, author and date. PDF, JPG, PNG and WebP are previewed; the original bytes are always what "Download" returns.
- **Remarks.** Comments and annotations belong to a version and a page and do not move to the next version. They can be edited, resolved and reopened. History records the changes.
- **States.** The engine owns status and maps it onto state groups, so no project needs special states:

  | Status                       | State group of the Acceptance item |
  | ---------------------------- | ---------------------------------- |
  | preparation (no version yet) | unstarted                          |
  | in approval                  | started                            |
  | corrections requested        | started                            |
  | approved                     | completed                          |

  A step sub-item is `unstarted` while locked or paused, `started` while available, `completed` when approved (including carried approvals). It reopens when a new version requires it.

- **Audit.** Every event (version added, approved, corrections requested, workflow changed, approvals reset) is written to work item activity and to an append-only `ApprovalEvent` table.

### Models

- `Approval`: issue (one-to-one), document (from B3), status, current_version.
- `ApprovalStep`: issue (one-to-one, the step sub-item), approval, name, approver, sort_order, unlock_mode (sequential, custom, always; default sequential), depends_on (M2M to self), restart_on_new_version (default true). The step's due date is the sub-item's due date (`target_date`); the sub-item's start and finish dates are its planned schedule, as for any work item, and are not set by the engine.
- `ApprovalVersion`: approval, number, document_version, workflow_snapshot (JSON copy of the steps as they were), review_blocked, approved_at, approved_by. Unique (approval, number).
- `ApprovalDecision`: version, step, decided_by, decided_at, carried, source_version, carried_from_version. Unique (version, step).
- `CorrectionRequest`: version, requested_by, comment, created_at.
- `Annotation`: document_version, page, kind (page, pin, rect), x, y, w, h (relative, 0 to 1), body, author, resolved_by, resolved_at, parent (for replies).
- `ApprovalEvent`: approval, version, actor, verb, payload JSON, created_at.

Annotations are stored as database rows, not as XFDF blobs (the prototype's canonical form in IndexedDB). This is a storage change only: rows can be queried and used for notifications, and the XFDF and annotated-PDF exports produce the same output as the prototype. The original file is never modified.

### PRs

**C1. Acceptance engine (API). Size L. Needs A1, B3.**

- The server-side guards for system-managed types are in place ([#553](https://github.com/OSM-Piatnica/pi-plane/pull/553), [#552](https://github.com/OSM-Piatnica/pi-plane/issues/552)): only `ensure_project_kind_type` links them. Settled in C1: a copied project keeps its links to approval and review types (`_copy_work_item_types` in `utils/project_duplicate.py`), since there is no acceptance switch per project; acceptance work items and their steps are not copied (`source_work_items` in `utils/project_copy_work_items.py`).
- As done: the engine owns the state of approval and review work items (setting it by hand answers `400` with `WORK_ITEM_STATE_SYSTEM_MANAGED`), a review work item cannot be created by hand (`WORK_ITEM_REVIEW_CREATED_BY_WORKFLOW`), and the state groups follow the acceptance and step statuses (`docs/acceptance.md`). A request for corrections needs a comment until C3 brings annotations.
- Models, migration, and a service module `utils/approval/engine.py` that is a port of `dist/workflow.js`: `prerequisites`, `validateWorkflow`, `availableApprovals`, `isComplete`, `startVersion` (carry logic), `configureLatest` (reset rules), `approveNext`. Keep the function boundaries so the two can be compared.
- Creating an item of kind `approval` creates its `Approval` with one default step; adding a step creates the sub-item and its `ApprovalStep`.
- Endpoints under `.../issues/<id>/approval/`: workflow (read, replace), `versions/` (add), `versions/<n>/`, `steps/<id>/approve/`, `request-corrections/`, `events/`.
- Permissions: the owner (assignees of the Acceptance item) and project admins configure and upload; only a step's approver approves it.
- Add the approval steps available to the person to the `to_approve` list of the focus endpoint (`utils/focus.py`, D9), which holds only the RACI approver until then; update `docs/focus.md`.
- Tests: every rule in the README sections "Workflow akceptacji" and "Równoległe i zawsze dostępne akceptacje", including the worked example (Treść from the start; Prawne and Brand need Treść; Prepress needs both; Właściciel always available), the reset-versus-keep rules on configuration change, and carried decisions.

**C2. Document viewer (web). Size L. Open: #564. Built before B3, against work item attachments.**

- `pdfjs-dist` (Apache-2.0) is in the pnpm catalog at 6.5.438 rather than the prototype's 4.10.38, through its legacy build (the modern build needs `Map.getOrInsertComputed` and `Math.sumPrecise`). It is loaded with dynamic `import()` only. A Vite plugin (`apps/web/vite-plugins/pdfjs-assets.ts`) publishes its CMaps, standard fonts, ICC profile and wasm decoders at `pdfjs/<version>/`. Licences are in the new `THIRD-PARTY-NOTICES.md`; the repository had no notices file before.
- `pdf-lib` is left out. Only C3's "PDF with comments" export uses it, so C3 adds it (and its notice): done in C3, 1.17.1 in the catalog, a dependency of `@plane/utils`.
- `apps/web/components/document-viewer/`: PDF and image (JPG, PNG, WebP, GIF; SVG through `<img>` only) rendering, previous/next page, zoom (minus, plus, fit, 100%, Ctrl + wheel), scrolling when zoomed, `DocumentThumbnail` of the first page. Each panel takes `renderOverlay(page)` for C3's annotation layer.
- Source-agnostic input `TDocumentSource`: a `url` or a `fetchFile(signal)`, plus name, mime type and optional `downloadUrl`, `thumbnailUrl`, `caption`. B3 plugs its documents in through it.
- Compare two files side by side with independent zoom and page in each panel, rendered from the original files. The dialog fills the window instead of being resizable by its corner: the Propel dialog takes no custom sizing. Panels follow the window size, and "Fit" follows them. A resizable window is [#568](https://github.com/OSM-Piatnica/pi-plane/issues/568).
- Other formats (AI, PSD, TIFF, Office): the source's `thumbnailUrl` if it has one, and "Download". "Open in SharePoint" waits for B3/B5, which know the SharePoint link.
- Attachments: clicking a PDF or image row opens the viewer (other files download as before), replacing `window.open` in `attachment-list-item.tsx`. The row menu has "Preview" and "Download", and "Compare" offers the work item's other PDFs and images. The attachment's declared mime type (`attributes.type`, already returned by the API) is now in `TIssueAttachment`.

**C3. Annotations and export. Size L. Needs C2.**

- API: CRUD on annotations per document version; resolve and reopen; replies.
- Web: Browse mode plus three tools (page comment, comment at a point, mark an area); markers use relative coordinates and scale with the page; comments for the current page listed under the preview; read-only in compare view and on older versions.
- Pure logic in `packages/utils/src/annotations/` with tests, ported from `dist/annotation-export.js`: coordinate conversion, XFDF serialise and parse (zero-based pages, source file name, IDs, authors, dates, Review / Completed for resolved remarks).
- Export: XFDF download; "PDF with comments" built in the browser with pdf-lib as standard Text and Square annotations with appearance streams, always starting from the original bytes, keeping annotations already present in the uploaded PDF.
- As built (see `docs/annotations.md`):
  - Model `DocumentAnnotation` (migration `0172_document_annotation`) with the plan's fields; replies have kind `reply` and copy their parent's page; `edited_at` added. Remarks on **PDF** versions only, as in Studio; only the **latest version** takes remarks and changes (`version_read_only` otherwise).
  - **Not on plain work item attachments**: they have no versions, and acceptance counts remarks per document version. Files to review belong in the store; B5 can bring SharePoint files into the attachment list as documents.
  - Permissions (the prototype has none): everyone who sees the document reads and adds remarks and replies, guests included; only the author edits; admins and members resolve and reopen any remark, guests their own; the author or a project admin removes one (with its replies).
  - For C1: `plane.utils.document_annotations.open_annotation_count(version)` / `has_open_annotations(version)` take a `DocumentVersion`, its ID or an `ApprovalVersion` (anything with `document_version_id`); C1's stub can call it.
  - Web: `DocumentVersionViewer` (`apps/web/components/document-annotations/`) wraps the C2 viewer; the viewer gained `renderFooter` and `renderCompareOverlay`. **No screen opens it yet**: B3 has no document screens; C4, C6 or B5 will open versions with it.
  - Changes are written to the work item's activity when the document has one; no notifications (C5).
  - Exports: `serializeXFDF` output matches the prototype byte for byte (tested). Replies are not exported. Two deliberate differences in `annotatedPDF`/`decodeXFDF`: the Review state is written as text strings, as PDF 32000-1 defines it, and pdf.js 6 has no `convertToViewportRectangle`, so corners are converted one by one. `downloadPDF` (the prototype's local server download) is not ported; `downloadExport` serves both files.
  - The deviations from the plan are tracked in [#589](https://github.com/OSM-Piatnica/pi-plane/issues/589).

**C4. Acceptance UI on the work item. Size L. Needs C1, C2.**

- Acceptance panel in work item detail and peek view: version list with thumbnail, author and date; steps with status, approver and due date; "Approve" per unlocked step; "Choose approval"; "Request corrections"; "Add version".
- Workflow editor ("Configure workflow"): add, reorder, remove steps; name, approver, due date; unlock rule with prerequisite picker; restart switch per step and the bulk switch; validation messages for cycles and missing dependencies; a warning before a change that resets approvals.
- Older versions shown read-only with their own steps and decisions; carried decisions show author, date and source version.
- History tab from `ApprovalEvent`.
- Timeline bar label: "v2 · 3/5 approved", or "corrections requested".
- Hide the manual state control for system-managed kinds.
- As built (see `docs/acceptance.md`, "On the work item"):
  - No migration. One small API change: C1's request-corrections stub now calls `plane.utils.document_annotations.open_annotation_count`, so an open remark on the version replaces the comment (decision 2); contract test added.
  - The panel is in the work item detail and the peek view (`apps/web/components/acceptance/`); steps list, versions with thumbnails (newest six), "Choose approval" lists the steps the person may approve (only the approver approves, so not "on behalf of" others as in Studio), corrections dialog, workflow editor with client-side checks and a reset warning, History tab.
  - New reusable uploader (`helpers/document-upload.ts`, `DocumentUploadButton`) against the B3 endpoints, with an incremental SHA-256 (`@plane/utils`). Native store: form POST or PUT after hashing. SharePoint: ranges to the upload session, hashed as sent; untested against a real tenant (B1). `proxy` uploads are refused (`upload_unsupported`).
  - Timeline label: one `GET approval/` per visible acceptance bar (no summary endpoint). Manual state control: disabled with a hint on the two property sidebars; state controls in list and board layouts are not changed (the server refuses, the toast is translated).
  - Left out: opening versions of the acceptance from anywhere but the panel (Approvals app, C6), notifications (C5), thumbnails of every version, other approvers' steps shown with an Approve button.
  - The deviations and the parts left out are tracked in [#598](https://github.com/OSM-Piatnica/pi-plane/issues/598).

**C5. Notifications. Size S. Needs C1.**

- Events to notifications and email through `notification_task` and the digest: step unlocked → its approver; corrections requested → owner and all approvers; new version → approvers whose steps need approval; approved → owner, approvers, subscribers.
- Due dates of steps use the existing work item due reminder; nothing new is built for reminders.
- Webhook events `approval.version_added`, `approval.step_approved`, `approval.corrections_requested`, `approval.approved`.
- As built (see `docs/acceptance.md`, section Notifications):
  - No migration. The service queues one task per action after the transaction commits (`transaction.on_commit` in `utils/approval/notifications.py`, task `bgtasks/approval_notification_task.py`); the engine rules are not copied: the service passes the steps that need approval (new version) or became available (decision).
  - Not through `notification_task`: the engine writes its activity directly, so that pipeline never runs for it. The task writes the same rows (`Notification` of the work item, `EmailNotificationLog`), so the instant email and the digest work unchanged; `send_email_notification` and the template `issue-updates.html` write the acceptance events in the receiver's language (`approval_updates` in every file of `email_locales`), and the inbox shows them from `notification.content.approval_*`.
  - D3 seam used: departments hear `approval_requested` (new version), `approval_decided` (step approved, corrections requested, approved; the last also `completed`) through `raci_recipient_ids`. "Step available" is a message to the approver and reaches no department.
  - One entry per person and action, by priority (approved, corrections, new version, available, step approved). The actor is told nothing. Only active project members who can see the work item are told (restricted guests only for acceptances they approve or own).
  - Email follows the existing preferences: "property changes" or "state changes" on, the final approval also "work item completed". By default only the final approval is emailed; the inbox always has the entry. A preference of its own would need a migration.
  - Left out: the webhook events (the `Webhook` model has one flag per object, so new events need a migration), and notifications for a workflow change that resets approvals or unlocks a step.
  - The deviations and the parts left out are tracked in [#593](https://github.com/OSM-Piatnica/pi-plane/issues/593).

**C8c. As built (see `docs/acceptance.md`, sections "Escalation after the due date" and "Who is told, by RACI letter"):**

- Migration `0180_approval_step_escalation` only adds the `escalated` event verb (a changed `choices` list). Code is in new modules (`utils/approval/escalation.py`, `bgtasks/approval_escalation_task.py`); `notifications.py` gets the constant, the priority and an `extra_direct` argument to `plan_notifications`.
- Task `escalate_overdue_approval_steps`, hourly (minute 20). It escalates the steps that are available on the latest version of an acceptance in approval (not locked, decided or paused) and late: from 09:00 of the calendar day after the due date, in the timezone of the project. Working days are not looked at (decision for simplicity; the due date reminder of work items uses a settings timezone, escalation the project's).
- Once per step, due date and version: the history event `escalated` (no actor) is the record, so a second run does nothing and a changed due date or a new version that makes the step wait again arms it again. No new column.
- Told: owners (directly or through a group), the approver, and the heads of the approver's department. D1 has no head field; the nearest thing, the group admins of the department group, is used. An approver without a department, or a department without a group admin, has no head to tell. Visibility, active membership and mail preferences are those of C5. The inbox entry has no triggering user; the email log needs one and uses the receiver, so the email and the digest leave the name out for this event.
- Not done: no entry in the activity of the work item (the history of the acceptance has the event); no notification for departments by RACI letter (the matrix has no event for it); the heads are not shown in any screen.
- Audit of the notifications by RACI letter: no gap in C5 that was small enough to fix. Findings and gaps in `docs/acceptance.md`.
- The deviations and the parts left out are tracked in [#630](https://github.com/OSM-Piatnica/pi-plane/issues/630).

**C8a. As built (see `docs/acceptance.md`, sections "Approvers suggested from RACI" and "Delegating a step"):**

- Migration `0178_approval_step_delegation` only adds the `delegated` event verb (a changed `choices` list). Service code is in new modules (`utils/approval/suggestions.py`, `utils/approval/delegation.py`, views in `approval_delegation.py`) to keep C8b and C8c conflict-free.
- Suggestions: `GET .../approval/approver-suggestions/` (owners and project admins). People of the departments with the RACI role approver on the work item, or on its parent when it has none; active project members only, guests included (decision 3); people who already approve a step last. Shown as chips under each approver picker in the workflow editor; never applied automatically. The default first step of a new acceptance still takes the owner (nothing is applied on creation); the editor is where suggestions appear.
- Delegation: `POST .../steps/<id>/delegate/` `{"approver_id"}` under the acceptance row lock. Who may: the step's approver, an owner or a project admin. Approver and owner only to the same department as the approver (a person without a department cannot delegate to anyone); a project admin to any project member. A step with a decision on the latest version is refused (`step_decided`); locked, available and paused steps can be delegated. `ApprovalStep.approver_id` and the sub-item assignee change, so later versions keep the new approver; the latest version's workflow copy follows without resetting approvals. `GET .../steps/<id>/delegates/` lists the candidates; the acceptance answer has `delegable_step_ids`.
- Notification: new event `delegated` to the new approver only (actor and previous approver are not told, no department hears it); same visibility rules as C5; inbox phrase and email text in all languages.
- The deviations and the parts left out are tracked in [#626](https://github.com/OSM-Piatnica/pi-plane/issues/626).

**C6. Approvals app. Size M. Needs C4, G1.**

- Rail app "Approvals" following the Studio screens: cards (thumbnail, version, stage, owner, due date), list and Kanban by stage, search and filters, CSV export of the list.
- Sections "Waiting for my approval", "Owned by me", "All".
- Full-screen Layout / Artwork page: versions on the left, viewer in the middle, steps and comments on the right.
- The deviations and the parts left out are tracked in [#620](https://github.com/OSM-Piatnica/pi-plane/issues/620).

**C8. SPEC-05 extensions (optional; each item needs explicit approval first). Size varies.**
None of these is in the Studio prototype. Decision 12 (section 10, taken 2026-12-05) adopts the ones marked below, in three PRs; the others are not adopted and must not be started without a new decision.

- Several files in one acceptance (a package per version). Not adopted.
- A reason attached to each individual rejection, and the owner's "fixed / explained" answer shown to the approver on the next version. Adopted: C8b.
- "Wait for everyone" mode: corrections collected from all approvers before the version is sent back. Not adopted.
- Approvers suggested from RACI (needs D2). Adopted: C8a.
- Delegation of a step to someone in the same department (needs D1). Adopted: C8a.
- Escalation after the due date; withdrawal of a version sent by mistake. Adopted: escalation in C8c, withdrawal in C8b.
- Notifications by RACI letter for acceptance events (needs D3). Adopted, but C5 already delivers them (departments hear acceptance events by role through D3), so C8c only checks for gaps.

- As built, C8b (migration `0179_approval_rejection_reasons`; details in `docs/acceptance.md`, "Reasons and answers" and "Withdrawing a version"):
  - A request for corrections already carries one reason per request (Studio allows one request per version, so "each rejection" is each request). Its **items** are the reason and the remarks that were open on the version when it was made (each remark has its own text and author). The owner or a project admin answers each item on the next version: fixed, or explained with a text (`CorrectionAnswer`). The approvers read them next to the new version. The engine is untouched: nothing unlocks a step by an answer.
  - Withdrawal: the latest version, while nobody decided on it (no decision of its own, a carried one does not count; no request for corrections). The version is kept with `withdrawn_at`, its number is not reused, the previous version is the latest again (`preparation` when it was the first), the steps lock again, and the approvers asked are told. The document stays.
  - Notifications: two new events, `corrections_answered` (the approvers of the steps that need approval on the latest version, with the count of answers in the email) and `version_withdrawn`. Neither reaches departments by RACI role.
  - Left out: answers cannot be sent before a newer version exists and only for the request on the version before the latest; the requester is not told separately when they are not an approver of a step that needs approval; no webhook events; the `Approvals` app (C6) does not show the answers yet.
  - The deviations and the parts left out are tracked in [#628](https://github.com/OSM-Piatnica/pi-plane/issues/628).

## 5. Workstream D: RACI and scheduling (request 3)

Already delivered before this plan: dependency shifting with confirmation, relation types with lag, parent date roll-up, working days, and the split of the planned finish (`finish_date`) from the due date (`target_date`, migration `0154`; see "Work item dates" in section 0). This workstream covers what the specs still list as missing. SPEC-01 and SPEC-03 speak of a single end date or "deadline"; map them onto the two fields here, never onto a new one.

### Design choices

- **Departments are user groups.** SPEC-02 proposes a new `WorkspaceDepartment`. Use `UserGroup` instead, with `kind` (group, department), `code`, `color`, `sort_order` and `is_active`. A person's department is the active department group they belong to; there is no field on `WorkspaceMember` (changed during D1, #476). This deviates from SPEC-02 on purpose (decision 5) and avoids two parallel dictionaries of the same organisation.
- **Letters are stored neutrally**: `responsible`, `approver`, `consulted`, `informed`. Locales display them: Polish O / Z / K / I, English R / A / C / I.
- **Schedule analysis runs on the server**, in one module that reuses the graph and working-day code of `utils/issue_reschedule.py`. The web app only draws results.

### PRs

**D1. Departments. Size M. Merged: #476.**

- Delivered: migration `0157_departments`; workspace settings "Departments" (list, code, colour, order, switch, import from a pasted list), managed by workspace admins only; "Department" column in member settings; members are managed on the Groups page. A person belongs to at most one active department (the API answers 409 or 400 otherwise); SSO sync joins the first department the provider lists and replaces one set by hand. See `docs/departments.md`.
- Changed from the plan: no `WorkspaceMember.department` field, and no picker in onboarding, on invitation or at sign-in; workspace admins assign people. Whether a person may be in several departments is [#508](https://github.com/OSM-Piatnica/pi-plane/issues/508); D2 and D9 must not rely on "the" department of a person more than that issue settles.

**D2. RACI on work items (SPEC-02). Size L. Needs D1. Merged: #542.**

- `IssueRaci` (issue, group, role), unique (issue, group); several `responsible` allowed. `group` is a department group (`UserGroup.kind = department`). Project switch "RACI" in feature toggles.
- Endpoints for read and bulk set; activity entries; included in project duplication.
- Web: RACI section in work item detail; list columns for responsible, approver, consulted; display property; filter "my department" and filter by role; timeline bar coloured by the responsible department (two colours for two).
- Edit rights: project admins and the project lead (decision 10).
- Changed from the plan: RACI is switched on twice, for the workspace (the G3 feature `raci`, now available) and per project; while either is off the rows are kept but not served or matched. A switched-off department keeps its roles (shown, and can be taken away) but gets no new or changed one; deleting a department or turning it into a plain group removes its roles. "My department" is every active department group the person belongs to directly, not one field, so it keeps working whatever [#508](https://github.com/OSM-Piatnica/pi-plane/issues/508) decides. The migration is `0163_issue_raci` on top of `0161`, because `0162` is taken by D6 (#539); whichever merges second re-points its dependency. See `docs/raci.md`.

**D3. RACI notifications and validation. Size M. Needs D2.**

- Workspace setting with the event-by-role matrix from SPEC-02, defaults as in the spec. `notification_task` adds members of matching departments to recipients.
- "Who will be notified" preview in work item detail.
- Project warnings panel: item without a responsible department, milestone without an approver, department with a letter but no members, item with no predecessor, item nothing depends on.
- **Open in [#563](https://github.com/OSM-Piatnica/pi-plane/pull/563)**, migration `0165_raci_notification_setting` (`RaciNotificationSetting`, one row per workspace, a JSON matrix over the defaults). How it was settled, and where it differs from the text:
  - The matrix is a section of Settings → Departments (workspace admins), not a page of its own. Events: new draft version or attachment (an attachment added), comment (added), approval requested and approved or rejected (stored and shown, sent by acceptance through `raci_recipient_ids`, workstream C), final version (state moves to the completed group), state or due date (`target_date`) changed. Other fields reach no department.
  - `notification_task` adds the direct members of active department groups with a ticked role who are active project members, per activity, with the sender `in_app:issue_activities:raci`; subscribers, mentioned people and the actor are left out of it, so nobody is told twice. A person in several departments is told when any qualifies (works whatever #508 decides).
  - "Who will be notified" is a folded list in the RACI section of the work item detail.
  - The warnings panel is a button with the number of warnings in the work items header, opening a dialog (project admins and members). Open work items only; review steps left out. The dependency warnings follow the prototype: top-level items only, only in a project that has a timeline relation, and the items that start the project (earliest start) or end it (latest finish), or have a due date, are not warned about. "Department with a letter but no members" counts members in the project, since only they are notified, and lists switched-off departments too.

**D4. Import and export. Size S. Needs D2.**

- Importer: `RACI` column (`O:RM;K:PR;Z:ZA`, both Polish and English letters accepted); labels of the form `O:XX` become RACI rows when RACI is on.
- Exporter writes the same column.
- Fix the known bug: importer accepts `module_name` as well as `modules` (`community_work_item_import.py`), with an export-then-import test. Verify the bug on a running instance first; the report was made from reading code.
- **Open: [#560](https://github.com/OSM-Piatnica/pi-plane/pull/560).** How it was done, and where it differs from the text:
  - The `module_name` bug does not exist in Pi-Plane. The report (`ZNANE-BLEDY.md` of the Gantt-RACI package) was read from `plane.utils.exporters` ("Module Name"), which the app never used and which was removed on 2026-10-29; the export the app runs (`plane.utils.porters`, `IssueExportSerializer`) writes "Modules", which the import reads. Not checked on a running instance (Docker was down); instead a test sends a work item through the export serializer and each file format and back through the import mapping, and it passed before the change. The existing DB round trip (`test_work_item_export_round_trip.py`) already covered modules in CSV, XLSX and JSON. The import now also reads a `Module Name` column (a test that failed before the change), for files from upstream Plane.
  - Export: column "RACI" in the "People" group of the export form; letters in the language of the person who exports (Polish O / Z / K / I, others R / A / C / I), department by code or else name, `;` in a name written `\;`; empty where RACI is off.
  - Import: roles only when RACI is on for the workspace and the project and the person importing may change roles (decision 10); otherwise one warning and `O:XX` labels stay labels. A label whose department is unknown stays a label. Switched-off departments get no role (as in the app). New import option "RACI roles". No activity entries, as for labels. Rules in `docs/raci.md`.

**D5. Schedule analysis and critical path. Size L. Merged: #475, #517; #519 open.**

- Delivered (#475): `utils/schedule_analysis.py`, a forward and backward pass over work items with both `start_date` and `finish_date`, and their relations (all four types, lag, working days). Per item: earliest and latest start and finish, total float, `is_critical`, and `needed_by`, the latest finish that lets every open work item downstream meet its due date (`target_date`). Due dates never make a work item critical; they only feed `needed_by`. Completed and cancelled items are fixed points. Cycles are reported and the rest is analysed.
- Endpoint `projects/<id>/schedule-analysis/` (optional module or cycle scope). Changed from the plan: no cache (invalidation would have to follow too many changes) and no pagination; a cap of 2000 dated work items, with `truncated` in the answer.
- Web: "Critical path" toggle on the timeline; Float and "Needed by" in work item detail; the Float display property for list, kanban and spreadsheet (#517); a "Critical path" filter (#519). Rules and limits are in `docs/critical-path.md`.
- Open: sorting by Float ([#518](https://github.com/OSM-Piatnica/pi-plane/issues/518)).

**D6. Baselines. Size M.**

- Delivered: `ProjectBaseline` (project, name, description, created_by, is_active, item_count) and `BaselineItem` (baseline, issue, start_date, finish_date, target_date, state group, completed_at), migration `0164_project_baselines`. Saving snapshots, in one query and a bulk insert, every live work item of the project with at least one of the three dates; undated ones are not stored. One active baseline per project (a partial unique constraint); a new one becomes active, older ones are kept, any can be made active, renamed or deleted. At most 20 per project. Project admins and members manage baselines; guests read them, limited to their own work items where the project says so.
- Endpoints `projects/<id>/baselines/` (list, save), `baselines/<id>/` (items, rename, activate, delete) and `baselines/variance/` (active or `?baseline=`, optional module or cycle scope).
- The ghost bar and the variance use the schedule, `start_date` to `finish_date`, as the timeline bar does, in working days of the project. The saved `target_date` is shown as a separate hollow marker when the deadline moved, and it does not count as schedule variance (the API answers no variance for it).
- Web: a "Baseline" menu on the timeline (show, save, picker, manage); a grey ghost bar under each moved bar with "+3 d" next to it; the end of the plan's variance on the button. Rules and limits are in `docs/baselines.md`.
- Left out: the list, kanban and spreadsheet column "Variance". It needs the comparison loaded outside the timeline, as #517 did for Float (a root store, loaders in each layout, a display property); a follow-up PR, [#543](https://github.com/OSM-Piatnica/pi-plane/issues/543).
- "What if" (unsaved shifts compared with the baseline) is out of scope for the first version; tracked in [#558](https://github.com/OSM-Piatnica/pi-plane/issues/558).

**D7. Date modes and external wait (SPEC-03). Size L. Needs D5.**

- SPEC-03's modes say which dates are firm. They map onto the existing fields; D7 adds no date field and no estimated duration (`finish_date` is the estimate, `duration` its length):

  | Mode             | Firm                        | Estimated                      | Behaviour                                                                                              |
  | ---------------- | --------------------------- | ------------------------------ | ------------------------------------------------------------------------------------------------------ |
  | `both` (default) | `start_date`, `finish_date` | none                           | today's behaviour                                                                                      |
  | `start_known`    | `start_date`                | `finish_date` (and `duration`) | a predecessor or relation that moves the finish gives a warning, not a relation conflict               |
  | `deadline_known` | `target_date`               | `start_date`, `finish_date`    | the latest start comes from D5; predecessors that push `finish_date` past `target_date` give a warning |

- New fields: `date_mode` (the three values above) and `is_external_wait`. Before adding `date_mode`, check whether it can be derived (for example `deadline_known` = a due date and no start date) and store it only if people need to set it against the data.
- Timeline rendering for both modes and a hatched bar for external wait; filter "waiting on external parties".
- Forecast view (SPEC-03 part 4) is deferred.
- **As built ([#574](https://github.com/OSM-Piatnica/pi-plane/pull/574), merged):** migration `0171_issue_date_mode` (depends on `0170_approval`). How it was settled, and where it differs from the text:
  - `date_mode` is **stored**, not derived. A work item in `start_known` or `deadline_known` has the same dates filled as one in `both`: the estimate is still a start and a finish, which the bar, the duration and D5 need. Deriving `start_known` from a missing finish or `deadline_known` from a missing start would leave the work item without a length, so without a bar, a duration or a latest start; only the person knows which date is firm.
  - `start_known`: a timeline rule that compares this work item's finish (blocked by it, finish to finish, start to finish on its finish side) is not enforced; the change is saved and answered `200` with `relation_warnings` (app API and `issue-dates/`; the public API saves without reporting it), the web app shows a warning toast, and the shift offer pushes nothing through that finish. Rules on its start stay enforced. Switching back to `both` while such a rule is broken is refused with `relation_date_conflict`.
  - `deadline_known`: relations behave as for `both` (predecessors push it through the D8 offer, whose `deadline_overrun_days` is the warning). D5 gains `latest_start_for_due` (own due date and `needed_by`, minus the length); the detail shows "Latest start", red when the earliest finish already passes the due date. The timeline shows the latest start only while the analysis is loaded (critical path on or a Float column), as Float.
  - `is_external_wait` changes no rule (the prototype also treats a wait as "end unknown"; here that is the person's choice of `start_known`); hatched bar, filter `is_external_wait` on the project, My work items, profile and archive lists.
  - Timeline: hatched bar (external wait), fading bar with "?" (`start_known`), dashed window to the due date and "start ?" (`deadline_known`); nothing of the mode on completed or cancelled work items.
  - Left out: history entries for the two fields, importer and exporter columns, and the forecast view. Rules in `docs/date-modes.md`.
  - The deviations and the parts left out are tracked in [#588](https://github.com/OSM-Piatnica/pi-plane/issues/588).

**D8. SPEC-01 leftovers. Size M. Merged: #478 (cause in the history, the project setting, sub-item behaviour pinned by tests); the deadline warning followed as D8b, done in #538.**

- Reschedule dialog warns when a shifted item's new `finish_date` passes its due date (`target_date`): "DEMO-41 will exceed its due date by 3 working days", counted in working days of the item's project. Not in #478, whose description says there is no deadline separate from the due date yet; the due date is that deadline, so this needed no D7. **D8b, done in [#538](https://github.com/OSM-Piatnica/pi-plane/pull/538):** the API computes the overrun per shifted item (`deadline_overrun_days`, with `previous_deadline_overrun_days` for an item late already) and the dialog only shows it. An item that was late already is warned about only when the shift makes it later still.
- Activity entry of a shifted item links to the item that caused the shift.
- Project setting "Offer to shift dependent items" (default on).
- Check that the cascade covers sub-items when a parent with roll-up is moved. #478 found it does not (roll-up is display only) and changed nothing; whether sub-items should follow, whether a rolled-up span should count in dependencies, and whether sub-items inherit a parent's predecessors are decision 15; recommended answers in D8c.
- Shifting backwards stays out of scope of D8. Tracked separately in [#521](https://github.com/OSM-Piatnica/pi-plane/issues/521).

**D8c. Sub-items when a parent is moved (decision 15). Size M. Needs D8 ([#478](https://github.com/OSM-Piatnica/pi-plane/pull/478)).**

- Starting point: [#478](https://github.com/OSM-Piatnica/pi-plane/pull/478) (section C) found that a parent keeps its own stored dates, relations are checked against those, and sub-items are not part of the shift offer. It changed no behaviour and left three questions open. Recommended decisions:
  1. **Sub-items follow a moved parent: opt-in in the reschedule dialog.** The sub-items are listed in the same dialog, default on, for both a manual move and a shift. Not moved silently, because sub-items may be placed outside the parent on purpose.
  2. **A parent with roll-up counts its rolled-up span in dependencies.** For relation checks and the shift offer, use the effective span (the roll-up where it extends past the parent's own dates), so a late sub-item pushes the parent's successors and no longer overruns them unreported. Do after 1.
  3. **Sub-items do not inherit the predecessors of their parent.** Inheriting creates implicit constraints across items and projects that are hard to explain. Revisit only if users ask once 1 and 2 are in.
- Update the tests and the table in `docs/working-days.md` from [#478](https://github.com/OSM-Piatnica/pi-plane/pull/478) to the new behaviour.
- **Done in [#540](https://github.com/OSM-Piatnica/pi-plane/pull/540)**, with the three answers above as decided on 2026-11-26. How it was settled, and where it differs from the text:
  - Sub-items follow by the working days the parent's start moved and keep their own length; all levels follow; completed, cancelled and non-editable sub-items and those the request changes stay; moved sub-items take their own dependents (and sub-items) along; the 100-item cap counts them, and a plan over it (or one a sub-item's dependent blocks) is offered without the sub-items. The history names the work item the person changed.
  - A parent moved earlier takes its sub-items earlier too, except one that would then break a relation where it is the successor. Changing only the parent's finish offers nothing.
  - API: the opt-in travels as `move_sub_items` (true or false) in the confirming request. A change that breaks no relation is only offered when the client sends `offer_sub_items: true` (the web app does), so clients that send neither flag keep today's behaviour. The offer gains `sub_items` and `shifts_with_sub_items` next to `shifts`.
  - With `is_reschedule_offer_enabled` off nothing moves along, sub-items included; the setting's description says so.
  - Effective span (answer 2) is used for relation date checks (updates, the timeline drag, new relations) and for the shift offer, only where the parent is the predecessor. A parent without dates of its own counts with its roll-up. A sub-item change is checked against its ancestors' relations only when it makes an ancestor's span later, so an overrun saved before D8c does not block shortening it.
  - Not done: schedule analysis (`utils/schedule_analysis.py`, critical path and float) still takes a parent with its own dates. Sub-items are nodes of their own there already; counting a parent's span on top needs a hierarchy-aware critical path, which is a separate decision (revisit with D5 follow-ups).

**D9. Focus endpoint: next tasks and blockers. Size M. Needs D2 for the department parts.**

- `workspaces/<slug>/focus/` (optionally per project) returns, for the current user and their department:
  - next: my open items ordered by `start_date`, then `finish_date`, startable ones first;
  - blocked: my items with unfinished predecessors, with who holds the predecessor;
  - waiting on us: other people's items blocked by mine;
  - to approve: approval steps available to me (from C1) and items where my department is the approver;
  - overdue: open items whose due date (`target_date`) has passed, and open items whose `finish_date` has passed.
- Work item detail gains "Blocked by" and "Blocking" summaries with owner and date, and a "Next" hint when an item completes.
- Web: "My view" panel in the project (SPEC-02) and the data source for workstream E.
- **API done in [#559](https://github.com/OSM-Piatnica/pi-plane/pull/559)** (no migration), as `workspaces/<slug>/focus/` and `workspaces/<slug>/projects/<id>/focus/`; see `docs/focus.md`. How it was settled, and where it differs from the text:
  - "My" items are those assigned to the person, directly or through a group they belong to. "My department" is every active department group they belong to directly, so several departments work whatever decision 13 settles.
  - A predecessor holds an item up while its relation cannot be met yet: blocked by and finishes after until the predecessor is completed or cancelled, starts after and finishes after start until it is started. Only "blocked by" and "starts after" make an item not startable. Lag is not checked. Other relation types hold nothing up.
  - "Waiting on us" is other people's open items held up by one of my open items (mine directly or through a group).
  - "To approve" holds the work items where one of my departments is the RACI approver, and since C1 the approval steps of acceptances that are mine and can be approved now (`approval_step` on the item).
  - Only work items the person may see take part (the work item list rules, guests included); a predecessor they may not see is counted, not shown. Each list has a `count` and its first `limit` items (50, at most 200); the number of queries does not depend on the number of items, and a test pins it.
  - **D9b (not started):** the web parts above (summaries in work item detail, the "Next" hint, the "My view" panel). The existing relations section of work item detail already lists blocked by and blocking.

## 6. Workstream E: Lite (request 2)

### Design

Lite is a separate app in the rail ("My tasks"), not a switch that hides parts of the full interface. A hidden-features mode has to be maintained on every screen and leaks whenever a new control is added; a small separate surface over the same data does not. Both apps open the same work items, so nothing is duplicated in the API.

What Lite shows:

- **Today and next**: the D9 lists as plain sections (To do now, Waiting on someone, Someone is waiting on me, To approve, Overdue).
- **Simple board**: three columns by state group (To do, In progress, Done) across the user's projects; drag changes state to the project's default state of that group.
- **Simple planning**: quick add with name, project, due date and "after task ..." (creates a `blocked_by` relation, nothing else); a compact two-week calendar strip. No lag, no other relation types, no timeline.
- **Simple detail**: title, description, state, dates, assignee, checklist of sub-items, comments, attachments with the viewer, "blocked by / blocking", and the review decision when the item is a review. No cycles, modules, estimates, labels, properties or activity filters. A link "Open in Projects" for everything else.

Who gets it:

- The person's `default_app` (G2, on `WorkspaceUserProperties`). Workspace setting for the default per role, for example guests land in Lite (E4).
- The user can switch at any time through the rail unless a workspace admin restricts a role to Lite (`WorkspaceMember.allowed_apps`, optional, later).

### PRs

**E1. Lite home (Today and next). Size M. Needs D9, G1.**

- As built ([#575](https://github.com/OSM-Piatnica/pi-plane/pull/575), no migration, no new endpoint): rail app `lite` ("My tasks") at `/:workspaceSlug/my-tasks/`, second in the rail, behind the `lite` workspace feature (now available) and open to every role, guests included. The home shows the five focus lists as sections; "To do now" is the startable part of `next` (those that start after today say when); "To approve" is left out while RACI is off and the list is empty. A work item opens in the Projects peek view until E3. See `docs/lite.md`.

**E2. Simple board and quick add with "after task". Size M.**

- As built ([#591](https://github.com/OSM-Piatnica/pi-plane/pull/591), no migration, no new endpoint): page "Board" at `/:workspaceSlug/my-tasks/board/`. Columns To do (backlog, unstarted), In progress (started), Done (completed in the last 14 days); the work items are those assigned to the person directly, from the workspace work item list, so group assignments are not on the board. Drag or the card's arrow buttons move a work item to the project's default state when it lies in the column, else the first state of the group by order. Quick add (name, project, due date, "after task" among the open work items on the board) assigns the new work item to the person and adds one `blocked_by` relation; the two-week strip counts open work items due per day and sets the quick add's due date. See `docs/lite.md`.

**E3. Simple work item detail. Size M.** Reuse the stores of the existing detail view; new presentation only.

- As built (no migration, no new endpoint): page `/:workspaceSlug/my-tasks/<KEY>-<n>/` (the work item's key, like `/browse/`), opened by the home, the board, the checklist and the relations; the peek view is no longer used by Lite. It shows title, description, state, assignees ("Assign to me"), the planning dates of the Projects detail, sub-items as a checklist, blocked by and blocking, attachments with the viewer, comments, and for a review the step's decision (Approve, Request corrections with a comment) through the approval endpoints; "Open in Projects" links to the full detail. The state select is the Projects one (grouped by state group, workflow-filtered), not a separate one grouped by the board's three columns; acceptances and reviews have no hand-set state. Lite's layout now mounts the reschedule, duplicate-cancel and parent-reopen dialogs. Left out: adding sub-items, adding relations, reactions, description versions, priority, the acceptance panel (C4). The deviations and the parts left out are tracked in [#600](https://github.com/OSM-Piatnica/pi-plane/issues/600). See `docs/lite.md`.

**E4. Default app per member and per role. Size S. Needs G2.**

- As built ([#596](https://github.com/OSM-Piatnica/pi-plane/pull/596), migration `0174_workspace_default_app_per_role`): a workspace admin sets a default app for each workspace role (admin, member, guest) in a new table `WorkspaceRoleDefaultApp` (one row per workspace and role, `app` nullable), not a field on `Workspace` or `WorkspaceMember`, so upstream models stay untouched (as D1 and G2 did). Precedence at landing: deep link, the person's own `default_app`, the default of their workspace role, last used app, the workspace root. A person's own choice wins; "Last used app" in the customise dialog means "no choice", so with a role default it reads "Workspace default: My tasks" and the last used app applies only when the role has no default. `GET`/`PATCH /api/workspaces/:slug/default-apps/`: every member reads `role` and the `default_app` that applies to them; admins also get `role_defaults` and `options` and are the only ones who write. The API rejects an unknown app, an app whose workspace feature is off, and an app the role cannot use (Initiatives for guests); a default whose app is switched off later reads as none (the row is kept) and the landing falls back. Web: a "Default app per role" section on the Features settings page (shown while more than one app can be chosen). See `docs/app-rail.md`.
- Left out: an admin setting another member's own default app (the brief of E4 here was roles only; the per-member `default_app` can still be written by the member), "restrict a role to Lite" (`WorkspaceMember.allowed_apps`, explicitly later), and a way for a person to opt out of the role default and get "last used" (needs a sentinel value).
- The deviations and the parts left out are tracked in [#602](https://github.com/OSM-Piatnica/pi-plane/issues/602).

**E5. Mobile layout pass for Lite. Size S.** Lite users are the likeliest to open a link from an email on a phone.

- As built (no migration, no API change): below 768 px the sidebar stays behind the header button (the Lite work item address now always shows it); main actions are 44 px high; text fields use 16 px text; home rows put the due date under the name; board columns are stacked and render 8 cards before "Show more" (arrows move cards); the review decision is also in a bar fixed to the page bottom, hidden while a field has focus; quick add is one field per line. Decisions are in `helpers/lite-mobile.ts` with tests. Dialogs are propel's (already screen-wide on a phone) and unchanged. Not verified in a browser: widths 360, 390, 768, landscape, the on-screen keyboard, long words in all languages. Left out: `dvh` for the shell, hover-only strip names, the property rows' fixed label column. See `docs/lite.md`.
- The deviations and the parts left out are tracked in [#618](https://github.com/OSM-Piatnica/pi-plane/issues/618).

## 7. Workstream F: initiatives and strategic goals (request 5)

### Design

One model, two levels: a **goal** states an outcome for a period; an **initiative** is a body of work toward it; projects (and optionally Epics) belong to initiatives. An initiative does not need a goal, and a project can belong to more than one initiative.

- `Initiative`: workspace, `kind` (goal, initiative), parent (a goal, nullable, only for kind initiative), name, description, lead, start_date, target_date, status (planned, active, paused, completed, cancelled), health (on track, at risk, off track), logo_props, colour, sort_order.
- `InitiativeProject` (initiative, project) and `InitiativeEpic` (initiative, issue of kind epic).
- `InitiativeUpdate`: initiative, author, health, text, created_at (periodic status notes).
- Progress rolls up from projects through `Issue.progress_objects`, so Epics and reviews are not double counted.
- Permissions: workspace admins and members manage; a user sees progress numbers only for projects they can access, and the response says when the roll-up is partial.

Leftovers to reuse: the reserved slug `initiatives`, `EFileAssetType.INITIATIVE_DESCRIPTION`, `initiativesSidebarCollapsed` in the theme store.

### PRs

**F1. Models and API. Size M. Merged: #472.** Decisions taken in review: delete is limited to workspace admins, the lead and the creator; workspace admins see every initiative and can link and unlink any project and Epic; a goal returns the de-duplicated Epics of its initiatives. See `docs/initiatives.md`.
**F2. Initiatives app: list, detail, add projects and Epics, status updates. Size L. Needs G1. Merged: #545.**

- Includes one API addition deferred from F1: a second progress figure for the Epics linked to an initiative, separate from the main one.
  - The main figure stays "work items in the linked projects". Linked Epics are not added to it, so an Epic inside a linked project is not counted twice.
  - The Epic figure is computed from each linked Epic's child work items with the existing Epic progress code (`utils/epic_progress.py`), under the same visibility rule as projects (inaccessible Epics are counted, not listed).
  - It serves an initiative that owns one Epic of a larger shared project without owning the whole project. Settle the response shape together with the screen that shows it.
- Delivered in #545, without a migration. Decisions and changes from the text above:
  - The Epic figure is `epic_progress` and `epic_progress_is_partial` on every list and detail response, next to `progress`. It counts the direct children of the visible linked Epics (no Epics under an Epic, as in `Issue.progress_objects`); a child in a project the person may not see is left out and makes it partial. `GET .../epics/` lists the visible linked Epics with the same figure per Epic, and `GET .../epics/search/` finds Epics the person may link. The detail page shows both figures as separate bars. `utils/epic_progress.py` holds only the "leave Epics out" condition, so the figure is built on `Issue.progress_objects` in `utils/initiatives.py`.
  - The `initiatives` feature switch is now available, and the endpoints answer 403 while it is off (a check F1 did not have). The rail app is for workspace admins and members only, as the API refuses guests.
  - Health is set only through status updates in the app; the properties panel shows it.
  - Images in descriptions use the new `INITIATIVE_DESCRIPTION` asset type, bound to the workspace.

**F3. Project list: filter and group by initiative; initiative chip in the project header. Size S. Open: #561.**

- Delivered without a migration. Decisions:
  - The project list (`projects/details/`) and one project return `initiative_ids` per project in a fixed number of queries. It is empty while the feature is off, for workspace guests, and for projects whose numbers the person may not see (`project_access`), as `project_ids` and the `project` filter of the initiative list.
  - The filter offers goals: a goal keeps the projects of its initiatives. Goals get no group of their own in "Group by"; a group's heading names the goal. "No initiative" is a filter value and the last group; a project in several initiatives shows in each of their groups.
  - The chip shows in both project navigation modes (breadcrumb and tabs): the first initiative with "+N" and a menu for several. Projects linked or unlinked in the Initiatives app update the list without a reload.
  - The grouping is a display option in memory, like the ordering; it is not saved per user.

**F4. Roadmap timeline: initiatives and their projects on a time axis (reuse `store/timeline/` and the gantt chart blocks). Size M. Open: #590.**

- As built (see `docs/initiatives.md`, "Roadmap"), without a migration or an API change:
  - A "Roadmap" page in the Initiatives app: goals, their initiatives and their projects as rows of the existing timeline, with a new timeline type `INITIATIVE` and its own store. Goals and initiatives fold.
  - Goals and initiatives keep their own dates; a missing side is taken from the rows below and the bar is hatched, and the work item bracket shows where the rows below overrun. Their bars can be moved and resized by admins and members; project bars are read only.
  - Projects the person may not see are one row per initiative with their number only, built from `hidden_project_count`; they are never named or dated, and their dates do not count. Archived projects are listed but left out of the span.
  - No dependency arrows and no milestones on the roadmap; F5's target metric is not shown.

**F5. Goals: goal level, progress across initiatives, optional target metric (name, start, target, current value). Size M.**

- As built (see `docs/initiatives.md`, "Target metric"), migration `0175_initiative_target_metric`:
  - Already there from F1, F2 and F4, so not rebuilt: the goal level (`kind`, a goal's initiatives under it, the goal screens in the Initiatives app and on the roadmap) and the progress across initiatives and projects the person may see (`utils/initiatives.py`, hidden projects counted and never named).
  - New: an optional target metric on `Initiative`, so on goals and initiatives alike (one model, one form; an initiative can follow a figure of its own): `metric_name`, `metric_unit`, `metric_start`, `metric_target`, `metric_current` (decimals, up to 14 whole digits and 6 decimals) and the read-only `metric_progress` `{percent, reached, direction}`. It is a figure apart from the work progress, never added to it. Handled: start equal to target, a target below the start (`direction` down), decimals, empty values (`null` progress), values without a name (400).
  - The current value is entered by hand (`PATCH`) or with a status update (`metric_value` on `POST .../updates/`, also kept on the update as history). The permissions are those of the initiative endpoints.
  - Web: a "Target metric" block on the detail page (figure, bar, form), a value field in the status update form, a "name: N%" chip in the list. Left out: the roadmap does not show the metric, and the sidebar tree shows none; a chart of the value over time (the updates carry the history) is not built.
  - The deviations and the parts left out are tracked in [#601](https://github.com/OSM-Piatnica/pi-plane/issues/601).

## 8. Workstream G: navigation (request 6)

### Recommendation

Put the switcher on the left, in the app rail that already exists, and keep the top bar for global actions. This is the common pattern in tools of this kind: a narrow vertical rail of apps, a contextual sidebar that belongs to the chosen app, and a top bar with search, create and notifications. It scales to more apps than top tabs do, keeps the full width for timelines and the document viewer, and matches what users already have (`AppRailRoot`, `Profile.is_app_rail_docked`).

| Rail app    | Contextual sidebar                                                         | Source   |
| ----------- | -------------------------------------------------------------------------- | -------- |
| Projects    | today's sidebar: home, inbox, your work, stickies, drafts, views, projects | existing |
| My tasks    | none, or a short list: Today, Board, Calendar                              | E        |
| Approvals   | Waiting for me, Sent by me, All                                            | C6       |
| Initiatives | goals and initiatives tree                                                 | F2       |
| Wiki        | workspace pages tree plus project pages                                    | G4       |

"Modes" are therefore apps. The remembered choice is the app the user lands in, not a flag that changes how each screen behaves.

Stickies stay under Projects and Home (they are personal notes, not a destination with its own navigation), with a quick "New sticky" in the top bar's create menu.

### PRs

**G1. App rail registry. Size M. Merged: #474.**

- Replace the single hard-coded item in `components/app-rail/app-rail-hoc.tsx` with a registry: key, label, icon, route prefix, `isEnabled(workspace, user)`, sidebar component. Route groups per app next to `(projects)` in `app/(all)/[workspaceSlug]/`.
- Rail shows only enabled apps; with one app it keeps today's behaviour.
- Keyboard shortcuts and command palette entries for switching apps.

**G2. Preferences. Size S. Needs G1. Merged: #480 (with G3).**

- `default_app`; landing redirect after sign-in; last used app remembered per workspace; rail order and hidden apps through the existing `WorkspaceUserPreference` pinning mechanism and the customise dialog.
- Changed from the plan: `default_app` is on `WorkspaceUserProperties` (the person's own setting, through `/user-properties/`), not on `WorkspaceMember`. The landing is decided once per user and workspace entry: deep link, then default app, then last used app, then the workspace root. A default per role, an admin setting another member's default and `allowed_apps` are left to E4.

**G3. Workspace feature switches. Size S. Merged: #480 (with G2).**

- Delivered: a `WorkspaceFeature` table (workspace, key, is_enabled; no row means off) for `lite`, `approvals`, `initiatives`, `wiki`, `raci`; `GET`/`PATCH /api/workspaces/<slug>/features/` (admins change); workspace settings page "Features"; the rail registry's `isEnabled` gets `features`.
- Each key is also marked "available" (`utils/workspace_features.py`, `packages/constants/src/workspace-features.ts`); `raci` is since D2 (#542), the others are not yet. The PR that builds a feature marks its key available and adds the feature's title and description strings. See `docs/workspace-features.md`.

**G4. Workspace wiki. Size L. Can be last. Open (spike and implementation in one PR).**

- `Page.is_global` and the `wiki` i18n namespace exist but there is no workspace route. Add workspace-level pages (`/:slug/wiki`), a tree with nesting, and a section listing project pages the user can access.
- Check the live server (`apps/live`) and page permissions for pages without a project before sizing this further; treat this PR as a spike plus implementation.
- As built: no migration (the `0177` that was reserved is not used). A workspace page is a `Page` with `is_global` and no active `ProjectPage` link; the API is `/api/workspaces/:slug/wiki/...` (`views/page/wiki.py`) behind the `wiki` feature, for workspace admins and members; guests have no access at all, because pages have no per-page sharing here. The live server needed two changes (the access check answers a null project, `ProjectPageService` uses the wiki endpoints), and the asset upload binding was widened for workspace pages. The spike also found that the page version task read a field that does not exist, so no version was ever saved; fixed. Left out: favorites, search and notifications for workspace pages (all need a project), drag and drop ordering (pages are moved with a dialog), "make a copy", a command palette entry beyond "Switch to Wiki". The live server change and the UI could not be run here. See `docs/wiki.md`.
- The deviations and the parts left out are tracked in [#629](https://github.com/OSM-Piatnica/pi-plane/issues/629).

**G5. Onboarding and empty states. Size S.**

- First-run hint that explains the rail; empty states in each app that say what it is for and link to the full Projects app.
- As built: no migration. The hint is a card (`<AppRailHint>`) shown once to a person with two or more apps whose rail is on screen; the dismissal is in `localStorage` per person and device, not per workspace, because a per-person flag in the profile or `WorkspaceUserProperties` would need a column. Empty states: a shared `AppEmptyState` for My tasks (home, board, detail) and the Initiatives roadmap; the Initiatives list gains "Open Projects". Left out: the Approvals app (C6, not merged: see the seam in `docs/app-rail.md`), the per-section texts of My tasks home and the Initiatives sidebar note (unchanged). See `docs/app-rail.md`.
- The deviations and the parts left out are tracked in [#619](https://github.com/OSM-Piatnica/pi-plane/issues/619).

## 9. Order and parallel work

```
Wave 1 (parallel):  A1   B1   D1   G1   D5   F1          (done except B1, which waits for a test tenant)
Wave 2:             A2   B2   D2   G2 G3   D6   D8 D8b D8c   F2
Wave 3:             B3 B4   C2   D3 D4   D9   A3   F3
Wave 4:             C1   C3   D7   E1 E2   A4   F4
Wave 5:             C4   C5   E3 E4   F5
Wave 6:             C6   E5   B5   G4 G5
Later, on approval: C8
```

Hard dependencies:

- C1 needs A1 and B3. C4 needs C1 and C2. C6 needs C4 and G1.
- D2 needs D1. D3, D4 and the department parts of D9 need D2. D7 needs D5.
- E1 needs D9 and G1. E4 needs G2.
- F2 needs G1.
- Workstream C does not depend on workstream D. Only the optional C8 items do.

First usable slices, in the order worth demonstrating:

1. Critical path and baselines on the timeline (D5, D6): no dependencies, visible at once.
2. RACI with departments and the importer (D1, D2, D4): the Procedura OSM template can be imported with roles.
3. Acceptance on the native store (A1, C1, C2, C4 with B3's native backend), then SharePoint switched on (B2, B4).
4. My tasks (D9, G1, E1 to E3).

## 10. Open decisions

Each has a default the plan assumes.

| #   | Decision                                                                                                                                                         | Default in this plan                                                                                                     | Affects          |
| --- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------ | ---------------- |
| 1   | Does the acceptance module replace the PowerApps flow, or only start it and receive the result? (Asked in SPEC-05.)                                              | Replace; expose webhooks so Power Automate can react                                                                     | C1, C5           |
| 2   | Who may request corrections, and is a comment required? (Studio has no accounts, so it does not say.)                                                            | The owner and any approver of a currently available step; needs a comment or at least one open annotation on the version | C1, C4           |
| 12  | Which SPEC-05 extensions to adopt, if any (list in C8)?                                                                                                          | Taken 2026-12-05: all but "several files" and "wait for everyone" (C8a, C8b, C8c)                                        | C8               |
| 3   | Do people outside the organisation (agencies, printers) review files?                                                                                            | Not in the first version; members and guests only                                                                        | C, B permissions |
| 4   | SharePoint access: app-only with `Sites.Selected`, or per-user delegated? Which site and who registers the app?                                                  | App-only; needs a test site and app registration before B1                                                               | B                |
| 5   | Departments as user groups instead of the new `WorkspaceDepartment` of SPEC-02?                                                                                  | Taken: user groups with kind "department", no per-member field (#476)                                                    | D1, D2           |
| 6   | Polish RACI letters O / K / I / Z shown per locale over neutral stored roles?                                                                                    | Yes                                                                                                                      | D2, D4           |
| 7   | Lite as a separate app, not a toggle on the full interface?                                                                                                      | Separate app                                                                                                             | E, G             |
| 8   | Goal → Initiative → Project, with a project allowed in several initiatives?                                                                                      | Yes                                                                                                                      | F                |
| 9   | Honour the attribution request in the Gantt-RACI packages (credit sentence in the PR description, co-author trailer in commits)?                                 | Yes, for PRs that actually use them: workstream D, and C8 if adopted                                                     | D, C8            |
| 10  | Who may edit RACI on a work item?                                                                                                                                | Project admins and project lead                                                                                          | D2               |
| 11  | Maximum file size for SharePoint documents?                                                                                                                      | 500 MB                                                                                                                   | B2               |
| 13  | One department per person, or several? ([#508](https://github.com/OSM-Piatnica/pi-plane/issues/508))                                                             | One (as merged in D1)                                                                                                    | D2, D3, D9       |
| 14  | Sort lists by Float? ([#518](https://github.com/OSM-Piatnica/pi-plane/issues/518))                                                                               | No; Float is read-only, the critical path filter (#519) covers "show me what is critical"                                | D5 follow-ups    |
| 15  | Sub-items and a moved parent (#478): should sub-items follow, should a rolled-up span count in dependencies, should sub-items inherit the parent's predecessors? | Taken 2026-11-26: the D8c answers ([#540](https://github.com/OSM-Piatnica/pi-plane/pull/540))                            | D8, D7           |
| 16  | `httpx` as a runtime dependency of the API, for the SharePoint client ([#523](https://github.com/OSM-Piatnica/pi-plane/issues/523), from #479)?                  | Yes: same pinned version 0.28.1; the production image gains `httpx` and `httpcore`                                       | B2               |

## 11. Risks

- **Browser access to Graph upload and download URLs.** Both are designed for this, but it has not been tried from this app's origin and tenant. B1 settles it; the fallback is an API proxy.
- **Files changed or deleted directly in SharePoint.** Handled by eTag and checksum checks, not prevented. Retention or version-trimming policies on the library can remove old versions; document the required library settings in `docs/sharepoint.md`.
- **System-managed states.** Projects with unusual state sets (no state in a group) need a fallback; the engine must fail with a clear message, not pick a random state.
- **Upstream merges.** `IssueType`, `Issue` and the sidebar are upstream files. Keep changes to them small and additive; put logic in fork-owned modules.
- **Bundle size.** pdf.js and pdf-lib are large; they must be loaded only when the viewer opens. Check with `pnpm doctor`.
- **Schedule analysis cost.** D5 computes per request without a cache, with a cap of 2000 dated work items (`MAX_ANALYSED_ITEMS`). Watch response times on the largest projects before adding callers (D7, D9, Lite); a cache needs the invalidation list in `docs/critical-path.md`.
- **Two end dates.** `finish_date` (planned end) and `target_date` (deadline) are easy to confuse, and the specs and prototypes use one word for both. Every step that mentions a date names the field; see "Work item dates" in section 0.
- **Migration collisions** between parallel PRs; renumber at merge.
- **Prototype gaps.** Studio has no accounts, roles or notifications, so permissions and recipients in workstream C are this plan's additions, not the prototype's; they are marked as such in section 4 and decision 2.
- **Notification volume.** RACI matrix and acceptance events add notifications; route them through the existing digest and respect user preferences.
