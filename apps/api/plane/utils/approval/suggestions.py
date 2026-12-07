# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""
Approvers suggested from RACI (roadmap step C8a). See ``docs/acceptance.md``.

The departments with the RACI role *approver* on the acceptance work item (or, when it has none, on its parent) are
the departments whose people are suggested as approvers of a step. A suggestion is only ever offered, never applied.
Only people who may be approvers are suggested: active project members, guests included (decision 3 of the roadmap,
the same check as ``service._check_approver``), who are active people and not bots.

``rank_suggestions`` is the part without a database: it filters and orders; ``approver_suggestions`` reads the
database.
"""

from __future__ import annotations

GUEST_ROLE = 5


def rank_suggestions(candidates, *, current_approver_ids=()) -> list[dict]:
    """
    Filter and order the candidates, each ``{"id", "name", "department_id", "department_order", "role",
    "is_member", "is_active", "is_bot"}``.

    Left out: anyone who is not an active member of the project, an inactive person, a bot, and anyone listed twice
    (the first entry counts). The order: people who do not approve a step of this workflow yet come first, then by
    the place of the department in the list, members before guests, and by name. ``already_approver`` tells which
    people already approve a step.
    """
    current = {str(user_id) for user_id in current_approver_ids}
    seen, ranked = set(), []
    for candidate in candidates:
        user_id = str(candidate["id"])
        if user_id in seen:
            continue
        if not candidate.get("is_member") or not candidate.get("is_active", True) or candidate.get("is_bot"):
            continue
        seen.add(user_id)
        ranked.append(
            {
                "id": user_id,
                "name": str(candidate.get("name") or ""),
                "department_id": str(candidate["department_id"]) if candidate.get("department_id") else None,
                "department_order": candidate.get("department_order") or 0,
                "is_guest": candidate.get("role") == GUEST_ROLE,
                "already_approver": user_id in current,
            }
        )
    ranked.sort(
        key=lambda person: (
            person["already_approver"],
            person["department_order"],
            person["is_guest"],
            person["name"].casefold(),
            person["id"],
        )
    )
    return ranked


def approver_department_ids(issue) -> tuple[list, str | None]:
    """
    ``(department ids, source)``: the departments with the role approver on the work item, in the order of the
    department list; when it has none, those of its parent. ``source`` is ``"issue"``, ``"parent"`` or None.
    """
    from plane.db.models import RaciRole
    from plane.utils.raci_notifications import issue_role_rows

    for source, issue_id in (("issue", issue.id), ("parent", issue.parent_id)):
        if issue_id is None:
            continue
        found = [group_id for group_id, role in issue_role_rows(issue_id) if role == RaciRole.APPROVER]
        if found:
            return found, source
    return [], None


def approver_suggestions(approval, current_approver_ids=()) -> dict:
    """
    ``{"raci_enabled", "source", "departments": [{"id", "name", "code"}], "people": [...]}`` for an acceptance: the
    people of its approver departments who may approve a step (see ``rank_suggestions``).
    """
    from plane.db.models import ProjectMember, User
    from plane.utils.departments import department_memberships
    from plane.utils.raci import project_raci_enabled

    issue = approval.issue
    empty = {"raci_enabled": False, "source": None, "departments": [], "people": []}
    if not project_raci_enabled(issue.project):
        return empty
    group_ids, source = approver_department_ids(issue)
    result = {**empty, "raci_enabled": True, "source": source}
    if not group_ids:
        return result

    # only active departments have members that count; one that is switched off is nobody's department
    memberships = list(
        department_memberships(approval.workspace_id).filter(group_id__in=group_ids).select_related("group")
    )
    groups = {membership.group_id: membership.group for membership in memberships}
    departments = [
        {"id": str(group_id), "name": groups[group_id].name, "code": groups[group_id].code or ""}
        for group_id in group_ids
        if group_id in groups
    ]
    user_ids = {membership.user_id for membership in memberships}
    roles = dict(
        ProjectMember.objects.filter(
            project_id=approval.project_id, member_id__in=user_ids, is_active=True
        ).values_list("member_id", "role")
    )
    users = {user.id: user for user in User.objects.filter(pk__in=user_ids)}
    order = {group_id: index for index, group_id in enumerate(group_ids)}
    candidates = []
    for membership in memberships:
        user = users.get(membership.user_id)
        if user is None:
            continue
        candidates.append(
            {
                "id": user.id,
                "name": user.display_name or "",
                "department_id": membership.group_id,
                "department_order": order.get(membership.group_id, 0),
                "role": roles.get(user.id),
                "is_member": user.id in roles,
                "is_active": user.is_active,
                "is_bot": user.is_bot,
            }
        )
    people = rank_suggestions(candidates, current_approver_ids=current_approver_ids)
    return {**result, "departments": departments, "people": people}
