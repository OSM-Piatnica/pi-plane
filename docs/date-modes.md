<!--
Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
SPDX-License-Identifier: AGPL-3.0-only
See the LICENSE file for details.
-->

# Date modes and external wait

Often only one date of a step is known: a request went to a supplier, so the start is known but the end depends on them; or samples must be on the line by a given day, so the due date is known but the start depends on the steps before. A work item's **date mode** says which of its dates are firm, and the **external wait** switch marks a step that waits on someone outside the organisation. Both are in the planning dates of the work item detail.

The modes add no date. They say how to read the dates a work item already has: start, finish (the planned end, the end of the timeline bar) and due date (the deadline). See "Work item dates" in `docs/plans/workflow-roadmap.md`.

## The modes

| Mode                             | Firm          | Estimate         | What changes                                                                                                                                                                                            |
| -------------------------------- | ------------- | ---------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Start and finish known (default) | start, finish | none             | nothing: every relation is enforced, as before the modes                                                                                                                                                |
| Start known, finish estimated    | start         | finish, duration | a relation that compares the finish of this work item is not enforced: the change is saved with a warning, and dependent work items are not moved through that finish. Relations on the start still are |
| Due date known, start estimated  | due date      | start, finish    | relations are enforced as usual (what comes before pushes the work item, and the shift offer warns when its finish passes the due date); the latest start that meets the due date is shown              |

Which relation compares which date: "blocked by" compares the blocker's finish with the blocked item's start; "starts before / after" compares two starts; "finishes before / after" compares two finishes; "starts before finish" compares a start with a finish. So for a work item whose finish is an estimate, "blocked by" it, "finishes before / after" and "starts before finish" (on its finish side) only warn; "starts before / after" and "blocked by" on its own start stay enforced.

Switching a work item back to "Start and finish known" while one of these relations is broken is refused with the usual relation conflict: move the dates first. Switching to "Start known, finish estimated" is always allowed and reports the broken relations as warnings.

A work item in "Due date known, start estimated" still needs a start and a finish (the estimate) to have a bar, a duration and a latest start; without a due date the detail asks for one.

### Why the mode is stored

The mode is a field of the work item (`date_mode`), not derived from which dates are filled. A work item in either of the new modes has the same dates filled as one in the default mode: the estimate is still a start and a finish, which the timeline bar, the duration and the critical path need. Deriving "start known" from a missing finish, or "due date known" from a missing start, would leave the work item without a length, so without a bar, a duration or a latest start. Only the person knows which of the dates is firm.

## External wait

A step that waits on a supplier, a laboratory or an office. Its timeline bar is hatched, and the filter **Waiting on external parties** (Yes / No) finds such work items in the project lists, My work items, profiles and archives. The switch changes no rule: for a wait whose end depends on the other party, choose "Start known, finish estimated" too. For a waiting step, "Needed by" (see `docs/critical-path.md`) tells by when the answer is needed.

## On the timeline

- External wait: grey stripes over the bar.
- Start known, finish estimated: the bar fades out towards its end and is followed by "?".
- Due date known, start estimated: a dashed window from the start to the end of the due date, and "start ?" before the bar, with the latest start ("start ? · latest 14 Jun") while the critical path analysis is loaded (critical path on, or a Float column shown).
- A completed or cancelled work item shows nothing of its mode, as its dates are what happened; the external wait stays hatched.

In the work item detail, "Latest start" appears under Float for a work item whose due date is firm, red when what comes before already pushes its earliest finish past the due date.

## API

- `date_mode`: `both` (default), `start_known` or `deadline_known`; `is_external_wait`: boolean. Read and written with the other fields of a work item, in the app and in the public API (`/api/v1/`).
- A date change (or mode change) that breaks a relation only through an estimated finish answers `200` with `relation_warnings` instead of `204`: a list of `{warning, warning_code: "relation_date_estimate", relation_type, issue_ref, related_ref, lag_days}`. The timeline endpoint `issue-dates/` adds the same list to its answer. The public API saves such a change without reporting the warning.
- The schedule analysis (`schedule-analysis/`) gives `latest_start_for_due` per work item: the latest start that still meets its own due date and its `needed_by`, keeping its length in working days; null without either, and for completed and cancelled work items.
- Filter: `is_external_wait` (and `is_external_wait__exact`) in the work item filters.

## Not done

- The forecast view (SPEC-03 part 4: an unfinished step whose planned finish has passed runs until today and pushes its successors, without changing stored dates).
- No history entry for a change of the mode or of the external wait switch.
- The importer and exporter do not carry the mode or the switch.
