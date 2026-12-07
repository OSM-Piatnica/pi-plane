# Approvals app

The Approvals app (roadmap step C6) is a rail app that lists every acceptance of a workspace in one place and opens one of them as a full-screen page. The acceptance itself (steps, versions, rules) is described in [`acceptance.md`](./acceptance.md); this page covers the list, the filters and the screen. The rules of the screens follow the Studio opakowan v5 prototype.

## Switching it on

A workspace admin switches on the workspace feature `approvals` ([`workspace-features.md`](./workspace-features.md)). Every workspace role then sees the app in the rail ([`app-rail.md`](./app-rail.md)), guests included, because a guest can be an approver. Without the feature the list endpoint answers `403` with `approvals_switched_off`.

## Who sees what

The list shows the acceptances of the projects the person is an active member of, with the same visibility as the work item lists: in a project that does not show guests everything, a guest sees only the work items they created. A guest still finds the acceptances in which they approve a step or are assigned. Archived and deleted work items and projects never appear.

Sections (the sidebar of the app and `?section=`):

- **Waiting for my approval** (`waiting`): a step of mine can be approved now.
- **Owned by me** (`owned`): I am an assignee of the work item, directly or through a group.
- **All** (`all`): everything the person may see.

## List

`GET /api/workspaces/:slug/approvals/` (`WorkspaceApprovalListEndpoint`, logic in `plane.utils.approval.listing`).

- Filters: `stage` (comma separated), `owner`, `approver`, `project`, `due_from`, `due_to`, `overdue`, `search` (name or key) and `order_by` (`due`, `-updated`, `name`). `limit` (50, at most 200) and `offset` page the list.
- The answer carries `count`, `section_counts` (ignores every filter), `stage_counts` (ignores the stage filter, so the board can show all columns), `today` (the date in the person's time zone) and the cards.
- The number of queries does not depend on the number of acceptances.

## Screens

- **Cards**: thumbnail of the current version, version, stage, owner, due date, steps approved, and a mark when the person is to decide.
- **Board**: one column per stage (preparation, in approval, corrections requested, approved). It shows what is loaded; a note says when more can be loaded.
- **List**: a table with the same fields.
- Search, a filter panel and sort order; the section, view and filters live in the address, so a link keeps them.
- **CSV export** of what matches the filters, at most 2000 rows; a notice says when the file was cut.
- **Approval page** `/:workspaceSlug/approvals/:projectId/:issueId/`: the versions on the left, the viewer in the middle (`DocumentVersionViewer`, with annotations and compare), the steps and the comments on the right. Decisions are made with the same endpoints as the panel on the work item.

## Left out

- Drag and drop between board columns: the stage follows the workflow, so it is not set by hand.
- Notifications and webhooks beyond C5.
