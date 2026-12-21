# Acceptance

An acceptance is a work item of the kind _approval_ that takes one document through approval, version after version. Each person who must approve it has a **step**, and a version is approved when every step has approved it. The rules are those of the Studio opakowań v5 prototype (sections "Workflow akceptacji" and "Równoległe i zawsze dostępne akceptacje" of its README). The server side is ported from its `dist/workflow.js` as `plane.utils.approval.engine`, which keeps the same function boundaries so the two can be compared.

This page describes the API (roadmap step C1), the notifications (C5) and, from [the screens](#on-the-work-item-c4), the acceptance panel (C4). The annotations a request for corrections can point at come with C3.

## Work items

- The acceptance itself is a work item of the project's _approval_ type. Creating one, through the app or the public API, creates its acceptance with one step: **Akceptacja projektu** (**Approval** for a person whose language is not Polish). The step's approver is the first assignee, or else the person who creates the work item. It is sequential, restarted by a new version, and due when the work item is due. A work item created another way (an import, a draft) gets its acceptance the first time its approval endpoints are called.
- **Starting an acceptance.** A person creates the work item and picks the **Acceptance** type in the new work item form, or presses **New acceptance** in the Approvals app, which opens the same form with that type selected. A project has the approval type only after it was first wanted: choosing it calls `POST /api/workspaces/<slug>/projects/<project_id>/issue-types/approval/`, which links the workspace's approval type to the project (creating it when needed) and answers that type. It is idempotent, open to project members and admins, and answers `400` for a project that does not use work item types. In the Approvals app, **New acceptance** offers only the projects the person may create work items in and that use work item types; with none, it explains that instead of opening the form. The type is offered for a new work item only: an existing work item can be switched neither into nor out of the kind.
- Each step is a sub-item of the project's _review_ type, assigned to its approver. Its due date is the step's due date.
- Both types are linked to the project when first needed (`ensure_project_kind_type`). A review work item cannot be created by hand (`400`, `WORK_ITEM_REVIEW_CREATED_BY_WORKFLOW`); it exists only as a step.
- **The engine owns the state** of both. Setting the state of an approval or review work item by hand is refused with `400` and `WORK_ITEM_STATE_SYSTEM_MANAGED`. The engine moves them, with a state activity, to the project's default state when it is in the right group, otherwise to the first state of that group. A project without a state in a group the engine needs answers `409` with `state_group_missing`.

| Acceptance status       | State group of the acceptance |     | Step status | State group of the step |
| ----------------------- | ----------------------------- | --- | ----------- | ----------------------- |
| `preparation`           | unstarted                     |     | `locked`    | unstarted               |
| `in_approval`           | started                       |     | `paused`    | unstarted               |
| `corrections_requested` | started                       |     | `available` | started                 |
| `approved`              | completed                     |     | `approved`  | completed               |

The status is `preparation` until the first version is added, then follows the latest version.

## Who may do what

- Everyone who can see the work item reads the acceptance.
- The **owners** (the assignees of the acceptance work item, directly or through a group) and project admins change the workflow and add versions.
- Only a step's approver approves it. An approver is an active member or guest of the project. A guest who otherwise sees only the work items they created still reaches an acceptance whose step they approve or which they own, and finds their steps in [focus](focus.md).
- An owner, or the approver of a step that can be approved now, requests corrections.

## The workflow

A step has a name, an approver, an optional due date, an **unlock rule** and a **restart** switch:

- `sequential` (the default): can be approved after every earlier step.
- `custom`: after the steps in `depends_on`. With none, it can be approved from the start.
- `always`: can be approved at any time. It is still required for the version to be approved.

The workflow must keep at least one step, its conditions must name steps that are there, a step cannot wait for itself, and the conditions cannot form a cycle (a sequential step waits for all earlier ones, so it can close one too). A step others wait for cannot be removed until their conditions no longer name it. At most 50 steps.

Each version keeps its own copy of the workflow. Changing the workflow changes the latest version only; older versions keep what they were approved under.

- A change to the **order, names, approvers, unlock rules or conditions**, or a step added or removed, **resets** the approvals of the latest version: its decisions are cleared and it is back in approval. A reset also lifts a request for corrections, as in the prototype.
- A change to **due dates** or **restart switches** keeps the decisions.

The answer to a workflow change says `reset` (decisions were cleared) and `changed`.

## Removing the file of a version (C8d)

For a file that must not be kept at all (another client's, something that must not be seen). `POST /versions/<n>/delete/` with `{"reason"?}` answers the acceptance with `remote_file_remains`. Any version can be removed, not only the latest.

- **Nobody has decided on the version** (no approval of its own, no request for corrections; remarks and replies do not count): whoever added the version, a project admin or a workspace admin. The reason is optional.
- **Somebody has decided on it**: a project admin or a workspace admin only, and `reason` is required (`reason_required`; at most 1,000 characters, `reason_too_long`). Anyone else gets `403` `not_allowed`.
- **What goes**: the bytes in the store, the remarks and replies on that version (hard-deleted), and the checksums and keys of the document version (`purged_at`; the number is never reused). A document left with no kept version is retired together with its attachment row, so no file name is left. The version can no longer be opened, downloaded or sent for approval (`file_removed`).
- **What stays, for everyone**: the version as a marker "File removed" with its number, who removed the file, when and why, and (if there were any) its decisions and requests for corrections; a `file_removed` event in the history. The reason is public to everyone who sees the acceptance.
- **State**: a version that was still the latest is withdrawn with it, so the acceptance goes back to the version before it (`preparation` when it was the only one); the approvers who were asked are told as for a withdrawal. Removing the file of an older version does not move the acceptance.
- **SharePoint**: an older version is deleted as a SharePoint version; the only version of a file Pi-Plane made goes with the file. Graph does not delete the current version of a file that has other versions, and a file that was linked from the library is not Pi-Plane's to delete: then the version is purged in Pi-Plane, `remote_file_remains` is true and the person is told to delete it in SharePoint. What is deleted lands in the SharePoint recycle bin, which only a SharePoint admin empties. Not verified on a real tenant (B1).
- **Not cleaned**: the name of a document that keeps other versions (every version shares it), mails already sent, and storage backups or bucket versioning.

## Versions

A version is a [document](document-store.md) version of the work item sent for approval. Every version of an acceptance is a version of the same document, newer than the one before, and its stored bytes must match what was uploaded.

When a new version is added:

- a step with **restart on** needs approval again;
- a step with **restart off** keeps its approval from the previous version when its name, approver and unlock conditions are unchanged. The carried decision keeps its author, its date and the version it was given on (`source_version`), and says which version it was carried from (`carried_from_version`). A changed due date does not stop the carry.
- a step not approved on the previous version needs approval;
- when every step is carried, the new version is approved at once.

Approvals are given on the latest version only. The conditions are checked again when the decision is saved: each write locks the acceptance, so two decisions on one acceptance take turns.

## Requests for corrections

A request for corrections pauses every approval of the latest version, `always` steps included, until a new version is added. It needs a comment (at most 2,000 characters), or at least one open remark on the version ([annotations](annotations.md)) when the comment is left empty. Decisions given before the request stay with that version, and a step with restart off carries them to the next one as usual.

## Reasons and answers (C8b)

From SPEC-05 ("przy każdym NOK poprawione / wyjaśnione", "w kolejnej rundzie oceniający widzi swoją uwagę i odpowiedź ownera"). Studio allows one request for corrections per version, so each request is one rejection, with its reason. Its **items** are:

- the request's own reason (its comment, when there is one), and
- every remark ([annotations](annotations.md)) that was open on the version's document when the request was made, even if it was resolved afterwards. Each remark has its own text, author and page.

On the next version the owner (or a project admin) answers each item: **fixed**, or **explained** with a text (at most 1,000 characters; required for an explanation). The endpoint is `POST .../approval/corrections/<request id>/answers/` with `{"answers": [{"annotation_id"?, "outcome": "fixed" | "explained", "text"?}]}` (no `annotation_id` is the request's own reason), and it answers the request with its items. An answer can be sent again and replaces the one before. Answers are possible only on the version that follows the one the request was made on, and only for the request of the version before the latest one (`request_not_current` otherwise); if that next version is withdrawn, the answers stay with the request and show on the next one sent.

The approvers read the items with their answers next to the new version (`previous_corrections` of `GET /versions/<n>/`, and in the panel above the steps), before deciding. This changes nothing in the engine: carry and reset, the pause after corrections and `review_blocked` work as before, and an answer does not unlock a step.

Answering tells the approvers of the steps that need approval on the latest version (`corrections_answered`, the email says how many items were answered). The history has a `corrections_answered` event.

## Withdrawing a version (C8b)

From SPEC-05 ("wycofanie rundy ... zostaje w historii"). The owner or a project admin withdraws the **latest** version while nobody has decided on it (`POST /versions/<n>/withdraw/`, which answers the acceptance): no approval was given on it (a decision carried from an earlier version is not one of its own) and no request for corrections was made on it. A version somebody decided on answers `409` with `version_decided`; an older version `409` with `not_latest_version`. The acceptance says whether the person may (`can_withdraw_version`).

- The version stays in the history, marked withdrawn (`withdrawn_at`, `withdrawn_by`), and keeps its number: the next version sent is numbered after every version there is, so a gap shows where one was withdrawn.
- The acceptance goes back to the state before it. The engine reads the latest version that was not withdrawn, so the previous version is the latest again with its own decisions and its own copy of the workflow (a change of the workflow made while the withdrawn version was latest is not applied to it), or the acceptance is back in `preparation` when it was the first version. The work item and the steps move with it: steps the version had made available lock again, and a request for corrections on the previous version is in force again.
- The document and its versions stay in the store (nothing is deleted); a file that must not be kept is removed with _Delete file_ (C8d, below).
- The approvers of the steps that were asked for approval on it (a step that kept its approval was not asked) are told (`version_withdrawn`); the person who withdrew it is not. Departments are not told by RACI role. The history has a `version_withdrawn` event.

## Notifications

Roadmap step C5. The service queues the notifications where it writes its events, after the transaction has committed and the lock on the acceptance is released (`plane.utils.approval.notifications`, task `plane.bgtasks.approval_notification_task`). A change that is refused tells nobody. Each person gets an entry in the inbox, written in their language by the web app, and an email log that the email tasks send at once or in the digest, as for any work item update. The entry names the work item, the version number and the person who acted.

| Event                    | Who is told                                                                                                            |
| ------------------------ | ---------------------------------------------------------------------------------------------------------------------- |
| New version              | the approvers of the steps that need approval on it (a step that keeps its approval, restart off, is not asked)        |
| A step becomes available | the approver of that step, when a decision unlocked it                                                                 |
| Corrections requested    | the owners and every approver                                                                                          |
| Version approved         | the owners, every approver and the subscribers of the work item                                                        |
| A step approved          | nobody directly: the next approver hears "available", and departments by role (below)                                  |
| Step delegated           | the new approver (C8a)                                                                                                 |
| Corrections answered     | the approvers of the steps that need approval on the latest version (C8b)                                              |
| Version withdrawn        | the approvers of the steps that were asked for approval on it (C8b)                                                    |
| A step is late           | the owners, the approver and the heads of the approver's department (see [escalation](#escalation-after-the-due-date)) |

- **Owners** are the assignees of the acceptance work item, directly or through a group.
- **Not the actor.** The person who made the change is never told. A person who qualifies for several events of one action hears one, the most important (approved, corrections, new version, available, step approved).
- **Departments (RACI).** With RACI on for the workspace and the project, the people of the departments with a role on the work item also hear the events the workspace's notification matrix gives that role (Settings → Departments): "approval requested" for a new version, "approved or rejected" for a step approved, corrections requested and the final approval (the last also "final version"). The inbox entry has the RACI sender. Nobody is told twice: a person who is also addressed directly is told as that. "Available" reaches no department, since it is a message to the approver.
- **Who may be told.** Only active members of the project who can see the work item. A guest of a project that does not show everything to guests sees only the work items they created, so they hear nothing about other acceptances, except those they approve or own (as the endpoints allow). The text of a request for corrections goes only into the notifications of people who may see it, which is everyone who is told.
- **Email** follows the preferences of each person, as for work item updates: it is sent when "Property changes" or "State changes" is on, and the final approval also when "Work item completed" is on (on by default). The inbox entry is made either way. People on an hourly or daily digest get the events in it. The email is written in the language of the profile; it names the step and the version, and for corrections it quotes the comment (one line, at most 500 characters).
- **Due dates of steps** use the existing work item due reminder (the step sub-item is assigned to its approver), and after the due date the step is [escalated](#escalation-after-the-due-date).

Left out: webhook events `approval.*` (the webhook subscriptions are fields of the `Webhook` model, which needs a migration), and notifications for a change of the workflow that resets the approvals or unlocks a step.

## Escalation after the due date

Roadmap step C8c (an extension from SPEC-05, adopted as decision 12). A step whose due date has passed and that nobody has dealt with is escalated once, by a task that runs every hour (`escalate_overdue_approval_steps`, `plane.bgtasks.approval_escalation_task`).

- **Which steps.** The acceptance is in approval, and the step is available on the latest version (its conditions are met) and not decided. A locked step cannot be approved yet, so it is not late; a step of an acceptance paused by a request for corrections, or already approved, is left alone, as is one without a due date. A step that keeps its approval on a new version (restart off) is decided, so it is not escalated.
- **When it is late.** From 09:00 of the calendar day after the due date, in the timezone of the project (Project settings). The due date itself is still in time. Working days and the weekend are not looked at: a step due on Friday is late on Saturday morning. (The due date reminder of work items, which says "overdue" to the assignee, uses one timezone for the whole instance; escalation uses the project's.)
- **Once.** Each escalation writes the history event `escalated` (no actor, the payload has the step, its due date and the version number). A step with an event for the same step, due date and version is not escalated again, so a second run does nothing. Moving the due date to another date, or a new version that makes the step wait again (restart on), is a new combination and escalates again when it is late. Nothing is stored on the step, and the event does not appear in the activity of the work item, only in the history of the acceptance.
- **Who hears.** The owners, the approver of the step, and the **head of the approver's department**. D1 has no field for a head of a department, so the nearest thing is used: the members of the department group with the role _Group admin_. An approver who belongs to no (active) department, or whose department has no group admin, has no head to tell, and nobody is invented. A person who is several of these hears one entry naming all the steps that concern them. Departments by RACI letter are not told (the matrix has no event for it).
- **Visibility and preferences** are those of the other events: only active members of the project who can see the work item are told (a guest hears only of an acceptance they approve or own); the inbox entry is always made, the email follows "Property changes" or "State changes".
- **Nobody is the actor.** It is an event of the system: the inbox entry has no triggering user and the text names nobody. The email log needs a user, so the receiver stands in, and the email and the digest leave the name out for this event.
- The inbox phrase is "The due date of the approval step X has passed"; the email says the same with the version, and the history "Step X: due date passed, escalated", all in every language.

## Who is told, by RACI letter

Roadmap step C8c, the check of the notifications by RACI letter (SPEC-02 and SPEC-05). The people of departments with a role on the work item are told by the workspace's matrix (Settings → Departments, defaults from SPEC-02), only when RACI is on for the workspace and the project. The table gives, for each event of an acceptance, who is told directly and which RACI letters are told through their departments with the default matrix. `tests/unit/utils/test_approval_escalation.py` pins it.

| Event                                   | Directly                                                 | Responsible | Approver | Consulted | Informed |
| --------------------------------------- | -------------------------------------------------------- | ----------- | -------- | --------- | -------- |
| New version (`version_added`)           | approvers of the steps that need approval                | yes         | yes      | no        | no       |
| Step available (`step_unlocked`)        | the approver of that step                                | no          | no       | no        | no       |
| Step approved (`step_approved`)         | nobody (the next approver hears "available")             | yes         | yes      | yes       | no       |
| Corrections requested                   | owners and every approver                                | yes         | yes      | yes       | no       |
| Version approved (`approved`)           | owners, every approver, subscribers                      | yes         | yes      | yes       | yes      |
| Step late (`escalated`)                 | owners, the approver, heads of the approver's department | no          | no       | no        | no       |
| Step delegated (`delegated`, C8a, #621) | the new approver                                         | no          | no       | no        | no       |
| Corrections answered (C8b, #623)        | approvers of the steps that need approval                | no          | no       | no        | no       |
| Version withdrawn (C8b, #623)           | approvers of the steps that needed approval              | no          | no       | no        | no       |

The last three rows describe the open pull requests of C8a and C8b and are checked again when they merge. Each letter is a column of the workspace's matrix, so a workspace that ticks other boxes changes the "yes" cells (the test uses the defaults). Whoever is also addressed directly is told as that, nobody is told twice for one action, and the person who acted is not told.

The check found no wrong recipient, missing label or missing translation: every event of preview has an inbox phrase in all 25 languages and an email text in the 24 email languages, and a rule (possibly "no department") in `RACI_EVENTS`; a test fails for an event that has none. Gaps that were not fixed, because they are decisions and not slips:

- The **owners do not hear of an approved step**, only of corrections and the final approval; departments with a role hear a step approved, the owner is not a department. SPEC-05 does not ask for it, and it would repeat what the next approver's "available" already says.
- **Departments by RACI letter do not hear** the events that were added after the matrix (`escalated`, `delegated`, `corrections_answered`, `version_withdrawn`): the matrix has six events and a seventh needs a migration and a column on the Departments page. A department that is responsible for the work item is told of the final approval but not of a late step.
- **Consulted and Informed do not hear a new version** (the SPEC-02 defaults give "approval requested" to Responsible and Approver); a workspace can tick it.
- The subscribers of the work item hear only the final approval.

## Approvers suggested from RACI

Roadmap step C8a. In the workflow editor, owners and project admins see one-click suggestions under each approver picker: the people of the departments that have the RACI role _approver_ on the work item, or on its parent when the work item has none (`docs/raci.md`, `docs/departments.md`). Only active members of the project are suggested, guests included, as for any approver; people who already approve another step come last. A suggestion only fills the picker: nothing is applied before the workflow is saved, and nothing is suggested while RACI is off for the project. Read with `GET /approver-suggestions/` (owners and project admins; `{raci_enabled, source, departments, people}`).

## Delegating a step

Roadmap step C8a. The approver of a step, an owner of the acceptance or a project admin can hand a step to someone else with **Delegate** on the step.

- The approver and an owner can hand it only to a person in the same department as the step's approver (a person's department is the active department group they belong to). When the approver has no department, they cannot delegate to anyone; a project admin can.
- A project admin can hand it to any member of the project (a guest member too, as for any approver).
- A step that already has a decision on the latest version cannot be delegated: the decision stays with the person who gave it. Locked, available and paused steps can be.
- The step's approver changes for good (later versions keep it); approvals already given on the latest version are kept. Older versions keep their own copy of the workflow.
- The history and the work item activity have a `delegated` event. The new approver is told (inbox and email by their preferences, like C5); the person who delegated and the previous approver are told in the history only, and no department hears about it.

`GET /steps/<step_id>/delegates/` lists who the caller may choose; `POST /steps/<step_id>/delegate/` takes `{"approver_id"}` and answers the acceptance. Errors: `delegate_not_allowed`, `no_department`, `other_department` (`403`), `step_decided` (`409`), `same_approver`, `invalid_approver`, `approver_required` (`400`).

## Templates that start an acceptance

A work item template can carry a `workflow` in its payload (`utils/approval/template_workflow.py`): steps with a name,
the **group** that approves, and an optional due offset in days. Such a template makes an acceptance, so it has no
`type_id`; applying it selects the approval type of the project (linking it first).

A step has one approver and a group has many people, so the person is **chosen when the acceptance is created**:

- applying the template lists, for each step, the people who may approve it in that project: members of the group
  (and of the groups below it) who are active members of the project. When a step has nobody, the template is
  refused and nothing is applied;
- the create request carries the chosen people as `approval_workflow` (`key`, `name`, `approver_id`,
  `approver_group_id`, `due_offset_days`, `unlock_mode`, `depends_on`, `restart_on_new_version`). The server checks
  that each approver belongs to the group of the step and to the project, and replaces the default step with
  these steps (`service.replace_workflow`);
- a due offset counts calendar days from the day the acceptance is created.

The editor of templates offers sequential steps only; the API also takes `custom` and `always` with `depends_on`.

## API

All paths are under `/api/workspaces/<slug>/projects/<project_id>/issues/<issue_id>/approval/`. A work item that is not an acceptance answers `404` with `not_an_approval`.

| Method and path                   | What it does                                                                                                                                                                                                                                                                  |
| --------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `GET /`                           | the acceptance: status, latest version, steps with their status and decision, `available_step_ids`, `my_available_step_ids`, `can_configure`, `can_request_corrections`                                                                                                       |
| `GET /workflow/`                  | the same                                                                                                                                                                                                                                                                      |
| `PUT /workflow/`                  | replaces the workflow: `{"steps": [{"id"?, "name", "approver_id", "due_date"?, "unlock_mode"?, "depends_on"?, "restart_on_new_version"?}]}`. A step without `id` is new; a step left out is removed (its sub-item is deleted). `depends_on` takes ids, or `key`s of new steps |
| `GET /versions/`                  | the versions, oldest first                                                                                                                                                                                                                                                    |
| `POST /versions/`                 | `{"document_version_id"}`: sends a document version for approval as the next version                                                                                                                                                                                          |
| `GET /versions/<n>/`              | one version with its own workflow, decisions and requests for corrections                                                                                                                                                                                                     |
| `POST /steps/<step_id>/approve/`  | `{"version"?}`: approves a step on the latest version                                                                                                                                                                                                                         |
| `POST /request-corrections/`      | `{"comment"}`: requests corrections on the latest version                                                                                                                                                                                                                     |
| `GET /approver-suggestions/`      | C8a: suggested approvers from RACI (owners and project admins)                                                                                                                                                                                                                |
| `GET /steps/<step_id>/delegates/` | C8a: who the caller may hand the step to                                                                                                                                                                                                                                      |
| `POST /steps/<step_id>/delegate/` | C8a: `{"approver_id"}`: hands the step over                                                                                                                                                                                                                                   |
| `POST /versions/<n>/withdraw/`    | withdraws the latest version while nobody has decided on it (C8b, below)                                                                                                                                                                                                      |
| `POST /versions/<n>/delete/`      | removes the file of a version for good: `{"reason"?}` (C8d, below)                                                                                                                                                                                                            |
| `GET /events/`                    | the history, newest first: created, workflow changed, approvals reset, version added, step approved, approved, corrections requested, step delegated, corrections answered, version withdrawn, escalated                                                                      |

Errors are `{"error": message, "error_code": code}`. A step that cannot be approved now answers `409` (`step_not_available`, `review_blocked`); a person who may not act answers `403` (`not_allowed`, `not_approver`); an invalid workflow answers `400` with the rule it breaks (`empty_workflow`, `duplicate_step`, `invalid_unlock_mode`, `missing_dependency`, `self_dependency`, `cycle`, `invalid_approver`).

## On the work item (C4)

A work item of the _approval_ kind shows an **Acceptance** panel in the work item detail and in the peek view (`apps/web/components/acceptance/`). It is read by everyone who sees the work item, guests who approve a step included.

- **Header.** The status (preparation, in approval, corrections requested, approved), "n / m approved", and "Configure workflow" for owners and project admins.
- **Versions**, newest first: thumbnail (the newest six; each reads the whole file), author, date, state and approvals given. "Show steps" shows the steps of that version, "Open" opens it in the document viewer with remarks and compare ([annotations](annotations.md)). An older version shows its own copy of the workflow and its own decisions, read-only; a decision carried from an earlier version shows author, date and "kept from version n".
- **Steps** of the shown version: status, approver, due date (red when late), unlock rule, restart switch, and for the person's own available steps **Approve**. **Choose approval** lists the steps the person may approve now. Only the approver approves, so unlike the prototype nobody approves on behalf of another person.
- **Request corrections** asks for a comment; when the latest version has open remarks the comment is optional (decision 2, the server counts them with `open_annotation_count`).
- **Add version** (owners and project admins who are members, not guests) picks a file and uploads it to the [document store](document-store.md), then sends it for approval. The first file makes a new document of the work item, later ones new versions of it.
- **Configure workflow**: add, reorder and remove steps; name, approver (members and guests of the project), due date, unlock rule with a prerequisite picker, restart switch per step and for all. Cycles, missing prerequisites, empty names and a removal that other steps depend on are shown at the step before saving, and a change that resets the approvals of the latest version asks first (the same rule as the server: order, names, approvers, unlock conditions, added or removed steps).
- **Withdraw** (C8b) on the latest version, with a confirmation, for owners and project admins while nobody has decided on it; a withdrawn version shows a "Withdrawn" badge and no steps. **Corrections to version n** (C8b) above the steps of a version that follows a request for corrections: each item with the owner's answer, and **Answer corrections** for owners and project admins on the latest version.
- **Delete file** (C8d) on a version whose file must not be kept, with a confirmation and a reason (required once somebody has decided); the row stays as a "File removed" marker, with its decisions. On the work item and on the full-screen page.
- **History** tab: the events of the acceptance.
- **Timeline bar**: "v2 · 3/5 approved", or "corrections requested". It reads the acceptance once per bar in view.
- **State**: the manual state control of approval and review work items is disabled in the properties; a refused change shows a translated message.

### Uploading a version

`helpers/document-upload.ts` and `DocumentUploadButton` do the B3 upload: begin, send the bytes as the store asks, finish with the SHA-256 computed in the browser (`Sha256` in `@plane/utils`, hashed slice by slice so large files stay out of memory).

- **Native store**: the file is hashed, then sent by a form POST (S3) or one PUT (Azure) to the signed address, without cookies.
- **SharePoint**: ranges of the file (the size the API names, a multiple of 320 KiB) are PUT to the upload session with `Content-Range` and hashed as they go; a failed range is retried twice. This needs the browser to reach Microsoft directly (CORS), which is not verified until B1; if the API answers `proxy`, the uploader refuses with `upload_unsupported`.

## Elsewhere

- [Focus](focus.md): `to_approve` lists the steps that are mine and can be approved now.
- [Duplicating projects](duplicating-projects.md): acceptances and their steps are not copied. The copy keeps the links to the approval and review types.
