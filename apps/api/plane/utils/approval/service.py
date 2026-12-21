# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""
The acceptance engine on the database (roadmap step C1): reads an acceptance into the shapes of
``plane.utils.approval.engine``, runs the engine, and writes the result back, with the states of the work items, the
work item activity and the ``ApprovalEvent`` history. See ``docs/acceptance.md``.

Every write takes a row lock on the ``Approval`` first, so two decisions on one acceptance take turns and the engine
always checks the conditions against what is saved ("conditions are checked again when the decision is saved").
Callers run these functions inside ``transaction.atomic()``.
"""

from __future__ import annotations

import datetime
import uuid

from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from plane.db.models import (
    Approval,
    ApprovalDecision,
    ApprovalEvent,
    ApprovalEventVerb,
    ApprovalStatus,
    ApprovalStep,
    ApprovalUnlockMode,
    ApprovalVersion,
    ChecksumStatus,
    CorrectionRequest,
    Issue,
    IssueActivity,
    IssueAssignee,
    IssueGroupAssignee,
    IssueTypeKind,
    Profile,
    ProjectMember,
    State,
)
from plane.utils.approval import engine
from plane.utils.approval.notifications import (
    APPROVED as EVENT_APPROVED,
    CORRECTIONS_REQUESTED as EVENT_CORRECTIONS_REQUESTED,
    STEP_APPROVED as EVENT_STEP_APPROVED,
    STEP_UNLOCKED as EVENT_STEP_UNLOCKED,
    VERSION_ADDED as EVENT_VERSION_ADDED,
    queue_approval_notifications,
)
from plane.utils.document_annotations import open_annotation_count
from plane.utils.project_issue_types import ensure_project_kind_type
from plane.utils.user_groups import group_ids_of_user

ADMIN_ROLE = 20
MAX_STEPS = 50
MAX_COMMENT_LENGTH = 2000

# The state group of the acceptance work item for each status
STATUS_GROUPS = {
    ApprovalStatus.PREPARATION: "unstarted",
    ApprovalStatus.IN_APPROVAL: "started",
    ApprovalStatus.CORRECTIONS_REQUESTED: "started",
    ApprovalStatus.APPROVED: "completed",
}
# The state group of a step's sub-item for each step status
STEP_GROUPS = {
    engine.STEP_LOCKED: "unstarted",
    engine.STEP_PAUSED: "unstarted",
    engine.STEP_AVAILABLE: "started",
    engine.STEP_APPROVED: "completed",
}

# The name of the first step of a new acceptance, in the language of the person who creates it
DEFAULT_STEP_NAMES = {"pl": engine.DEFAULT_STEP_NAME, "en": "Approval"}


class ApprovalRequestError(Exception):
    """A request the acceptance refuses: ``{"error": message, "error_code": code}`` with an HTTP status."""

    def __init__(self, code: str, message: str, http_status: int = 400):
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status


# --- Reading -------------------------------------------------------------------------------------------------------


def current_steps(approval) -> list[ApprovalStep]:
    """The steps of the workflow as it is now, in order, with their sub-items and conditions."""
    return list(
        ApprovalStep.objects.filter(approval=approval, issue__deleted_at__isnull=True)
        .select_related("issue")
        .prefetch_related("depends_on")
        .order_by("sort_order", "created_at")
    )


def step_dict(step: ApprovalStep) -> dict:
    """A step in the engine's shape. IDs are strings; ``due`` is the sub-item's due date (``target_date``)."""
    due = step.issue.target_date if step.issue_id else None
    return {
        "id": str(step.id),
        "name": step.name,
        "approver": str(step.approver_id) if step.approver_id else None,
        "due": due.isoformat() if due else None,
        "restart": step.restart_on_new_version,
        "mode": step.unlock_mode,
        "depends_on": sorted(str(other.id) for other in step.depends_on.all()),
    }


def decision_dict(decision: ApprovalDecision) -> dict:
    return {
        "step_id": str(decision.step_id),
        "author": str(decision.decided_by_id) if decision.decided_by_id else None,
        "date": decision.decided_at.isoformat(),
        "source_version": decision.source_version,
        "carried": decision.carried,
        "carried_from_version": decision.carried_from_version,
    }


def version_dict(version: ApprovalVersion | None) -> dict | None:
    if version is None:
        return None
    return {
        "number": version.number,
        "workflow": engine.snapshot(version.workflow_snapshot or []),
        "approvals": [decision_dict(decision) for decision in version.decisions.all().order_by("decided_at")],
        "review_blocked": version.review_blocked,
        "approved": version.approved_at is not None,
    }


def latest_version(approval) -> ApprovalVersion | None:
    """The newest version that was not withdrawn (C8b): a withdrawn version is history, not the state."""
    return ApprovalVersion.objects.filter(approval=approval, withdrawn_at__isnull=True).order_by("-number").first()


def engine_state(approval, steps=None, latest=None) -> dict:
    """The acceptance in the engine's shape. Only the latest version is loaded: no rule reads older ones."""
    steps = current_steps(approval) if steps is None else steps
    latest = latest_version(approval) if latest is None else latest
    latest_dict = version_dict(latest)
    return {"workflow": [step_dict(step) for step in steps], "versions": [latest_dict] if latest_dict else []}


# --- People --------------------------------------------------------------------------------------------------------


def is_project_admin(project_id, user) -> bool:
    return ProjectMember.objects.filter(project_id=project_id, member=user, role=ADMIN_ROLE, is_active=True).exists()


def is_owner(approval, user) -> bool:
    """An owner is an assignee of the acceptance work item, directly or through one of their groups."""
    issue = approval.issue
    if IssueAssignee.objects.filter(issue=issue, assignee=user, deleted_at__isnull=True).exists():
        return True
    group_ids = group_ids_of_user(issue.workspace_id, user.id)
    return (
        bool(group_ids)
        and IssueGroupAssignee.objects.filter(
            issue=issue, group_id__in=list(group_ids), deleted_at__isnull=True
        ).exists()
    )


def can_configure(approval, user) -> bool:
    """The owners and project admins configure the workflow and add versions."""
    return is_project_admin(approval.project_id, user) or is_owner(approval, user)


def can_request_corrections(approval, user, state=None) -> bool:
    """
    Decision 2 of the roadmap: an owner, or the approver of a step that can be approved now on the latest version.
    """
    state = engine_state(approval) if state is None else state
    if not state["versions"]:
        return False
    if state["versions"][-1].get("review_blocked"):
        return False
    if is_owner(approval, user):
        return True
    return any(step.get("approver") == str(user.id) for step in engine.available_approvals(state["versions"][-1]))


def _check_approver(project_id, approver_id):
    """An approver is an active member of the project; guests count (decision 3: members and guests only)."""
    if not approver_id:
        raise ApprovalRequestError("approver_required", "Every step needs an approver.")
    try:
        approver_uuid = uuid.UUID(str(approver_id))
    except ValueError:
        raise ApprovalRequestError("invalid_approver", "The approver is not a member of this project.")
    if not ProjectMember.objects.filter(project_id=project_id, member_id=approver_uuid, is_active=True).exists():
        raise ApprovalRequestError("invalid_approver", "The approver is not a member of this project.")
    return approver_uuid


def default_step_name(user) -> str:
    language = Profile.objects.filter(user=user).values_list("language", flat=True).first() if user else None
    return DEFAULT_STEP_NAMES["pl"] if (language or "").startswith("pl") else DEFAULT_STEP_NAMES["en"]


# --- States and history --------------------------------------------------------------------------------------------


def _state_of_group(project_id, group, cache):
    """
    The state a system-managed work item takes for a group: the project's default state when it is in the group,
    otherwise the first state of the group. A project without a state in the group is refused with a clear error.
    """
    if group not in cache:
        states = State.objects.filter(project_id=project_id, group=group, is_triage=False).order_by(
            "-default", "sequence", "created_at"
        )
        cache[group] = states.first()
    state = cache[group]
    if state is None:
        raise ApprovalRequestError(
            "state_group_missing",
            f"The project has no state in the {group} group, which the acceptance needs. Add one in the project's "
            "states.",
            409,
        )
    return state


def _move(issue: Issue, group: str, actor, cache, epoch) -> bool:
    """Put a work item into a state of ``group`` (when it is not in that group already), with a state activity."""
    current = issue.state
    if current is not None and current.group == group:
        return False
    state = _state_of_group(issue.project_id, group, cache)
    issue.state = state
    issue.save()
    IssueActivity.objects.create(
        issue_id=issue.id,
        actor=actor,
        verb="updated",
        field="state",
        old_value=current.name if current else None,
        new_value=state.name,
        old_identifier=current.id if current else None,
        new_identifier=state.id,
        comment="updated the state to",
        project_id=issue.project_id,
        workspace_id=issue.workspace_id,
        epoch=epoch,
    )
    return True


def sync_states(approval, actor, state=None, steps=None) -> str:
    """
    Store the status the engine gives and move the acceptance work item and the step sub-items to the matching state
    groups. Returns the status.
    """
    steps = current_steps(approval) if steps is None else steps
    state = engine_state(approval, steps=steps) if state is None else state
    status = engine.status_of(state)
    cache, epoch = {}, timezone.now().timestamp()
    issue = Issue.objects.select_related("state").get(pk=approval.issue_id)
    _move(issue, STATUS_GROUPS[status], actor, cache, epoch)
    for step in steps:
        sub_item = Issue.objects.select_related("state").get(pk=step.issue_id)
        _move(sub_item, STEP_GROUPS[engine.step_status(state, str(step.id))], actor, cache, epoch)
    if approval.status != status:
        approval.status = status
        approval.save(update_fields=["status", "updated_at"])
    return status


def record(approval, verb, actor, version=None, payload=None, comment=None):
    """Append an event to the history and to the activity of the acceptance work item."""
    payload = payload or {}
    ApprovalEvent.objects.create(
        approval=approval,
        version=version,
        actor=actor,
        verb=verb,
        payload=payload,
        project_id=approval.project_id,
        workspace_id=approval.workspace_id,
    )
    IssueActivity.objects.create(
        issue_id=approval.issue_id,
        actor=actor,
        verb=verb,
        field="approval",
        new_value=str(version.number) if version is not None else None,
        comment=comment or verb.replace("_", " "),
        project_id=approval.project_id,
        workspace_id=approval.workspace_id,
        epoch=timezone.now().timestamp(),
    )


# --- Creating ------------------------------------------------------------------------------------------------------


def _lock(approval) -> Approval:
    return Approval.objects.select_for_update().select_related("issue").get(pk=approval.pk)


def _create_step(approval, *, name, approver_id, due, mode, restart, sort_order, actor) -> ApprovalStep:
    """A new step: its sub-item of kind review under the acceptance, assigned to the approver, and its row."""
    project = approval.issue.project
    review_type = ensure_project_kind_type(
        project, IssueTypeKind.REVIEW, created_by_id=getattr(actor, "id", None), require_types_enabled=False
    )
    sub_item = Issue.objects.create(
        project_id=approval.project_id,
        workspace_id=approval.workspace_id,
        name=name,
        parent_id=approval.issue_id,
        type=review_type,
        state=_state_of_group(approval.project_id, "unstarted", {}),
        target_date=due,
    )
    IssueActivity.objects.create(
        issue=sub_item,
        actor=actor,
        verb="created",
        comment="created the issue",
        project_id=approval.project_id,
        workspace_id=approval.workspace_id,
        epoch=timezone.now().timestamp(),
    )
    if approver_id:
        IssueAssignee.objects.create(
            issue=sub_item, assignee_id=approver_id, project_id=approval.project_id, workspace_id=approval.workspace_id
        )
    return ApprovalStep.objects.create(
        issue=sub_item,
        approval=approval,
        name=name,
        approver_id=approver_id,
        sort_order=sort_order,
        unlock_mode=mode,
        restart_on_new_version=restart,
        project_id=approval.project_id,
        workspace_id=approval.workspace_id,
    )


def is_approval_item(issue) -> bool:
    return issue is not None and issue.type_id is not None and issue.type.kind == IssueTypeKind.APPROVAL


def ensure_approval(issue, actor) -> Approval | None:
    """
    The acceptance of a work item of kind approval, created with one step when it has none: the step is approved by
    the owner (the first assignee, else the person who creates it) and due when the work item is due.
    """
    if not is_approval_item(issue):
        return None
    existing = Approval.objects.filter(issue=issue).first()
    if existing is not None:
        return existing
    with transaction.atomic():
        approval = Approval.objects.create(issue=issue, project_id=issue.project_id, workspace_id=issue.workspace_id)
        owner_id = (
            (
                IssueAssignee.objects.filter(issue=issue, deleted_at__isnull=True)
                .order_by("created_at")
                .values_list("assignee_id", flat=True)
                .first()
            )
            or getattr(actor, "id", None)
            or issue.created_by_id
        )
        _create_step(
            approval,
            name=default_step_name(actor),
            approver_id=owner_id,
            due=issue.target_date,
            mode=ApprovalUnlockMode.SEQUENTIAL,
            restart=True,
            sort_order=10000,
            actor=actor,
        )
        record(approval, ApprovalEventVerb.CREATED, actor, comment="created the acceptance")
        sync_states(approval, actor)
    return approval


# --- Workflow ------------------------------------------------------------------------------------------------------


def _parse_date(value):
    if value in (None, ""):
        return None
    try:
        return datetime.date.fromisoformat(str(value))
    except ValueError:
        raise ApprovalRequestError("invalid_due_date", "A due date must be a date (YYYY-MM-DD).")


def _clean_steps(approval, payload, existing_by_id):
    """
    The steps of a workflow request, checked: ``[{"id"?, "key"?, "name", "approver_id", "due_date"?, "unlock_mode"?,
    "depends_on"?, "restart_on_new_version"?}]``. A new step has no ``id``; ``depends_on`` names steps by ``id``, or a
    new step by its ``key``. Returns the cleaned entries, each with ``ref``: its ID, or ``new:<key>``.
    """
    if not isinstance(payload, list):
        raise ApprovalRequestError("invalid_workflow", "The workflow must be a list of steps.")
    if len(payload) > MAX_STEPS:
        raise ApprovalRequestError("too_many_steps", f"A workflow has at most {MAX_STEPS} steps.")
    refs, keys, cleaned = set(), {}, []
    for index, entry in enumerate(payload):
        if not isinstance(entry, dict):
            raise ApprovalRequestError("invalid_workflow", "Each step must be an object.")
        step_id = entry.get("id")
        if step_id:
            if str(step_id) not in existing_by_id:
                raise ApprovalRequestError("unknown_step", "A step of the request is not a step of this acceptance.")
            ref = str(step_id)
        else:
            key = str(entry.get("key") or f"__{index}")
            ref = f"new:{key}"
            keys[key] = ref
        if ref in refs:
            raise ApprovalRequestError("duplicate_step", "Steps must have different IDs.")
        refs.add(ref)
        name = str(entry.get("name") or "").strip()
        if not name:
            raise ApprovalRequestError("name_required", "Every step needs a name.")
        if len(name) > 255:
            raise ApprovalRequestError("name_too_long", "A step name has at most 255 characters.")
        mode = entry.get("unlock_mode") or ApprovalUnlockMode.SEQUENTIAL
        if mode not in ApprovalUnlockMode.values:
            raise ApprovalRequestError("invalid_unlock_mode", "Invalid unlock mode.")
        depends_on = entry.get("depends_on") or []
        if not isinstance(depends_on, list):
            raise ApprovalRequestError("invalid_workflow", "depends_on must be a list.")
        restart = entry.get("restart_on_new_version", True)
        cleaned.append(
            {
                "ref": ref,
                "name": name,
                "approver_id": _check_approver(approval.project_id, entry.get("approver_id")),
                "due": _parse_date(entry.get("due_date")),
                "mode": mode,
                "raw_depends_on": [str(item) for item in depends_on],
                "restart": restart is not False,
            }
        )
    for entry in cleaned:
        # a condition names a step by ID, or a new step by its key; anything else stays as it is, and the engine
        # refuses it as a removed step
        entry["depends_on"] = [keys.get(item, item) for item in entry.pop("raw_depends_on")]
    return cleaned


def _engine_steps(cleaned) -> list[dict]:
    return [
        {
            "id": entry["ref"],
            "name": entry["name"],
            "approver": str(entry["approver_id"]),
            "due": entry["due"].isoformat() if entry["due"] else None,
            "restart": entry["restart"],
            "mode": entry["mode"],
            # conditions are kept only for "custom", as the editor offers them only there
            "depends_on": entry["depends_on"] if entry["mode"] == ApprovalUnlockMode.CUSTOM else [],
        }
        for entry in cleaned
    ]


def _set_approver(sub_item, old_approver_id, new_approver_id):
    if old_approver_id == new_approver_id:
        return
    if old_approver_id:
        IssueAssignee.objects.filter(issue=sub_item, assignee_id=old_approver_id, deleted_at__isnull=True).delete(
            soft=False
        )
    if (
        new_approver_id
        and not IssueAssignee.objects.filter(
            issue=sub_item, assignee_id=new_approver_id, deleted_at__isnull=True
        ).exists()
    ):
        IssueAssignee.objects.create(
            issue=sub_item,
            assignee_id=new_approver_id,
            project_id=sub_item.project_id,
            workspace_id=sub_item.workspace_id,
        )


def replace_workflow(approval, payload, actor) -> dict:
    """
    Replace the workflow (add, reorder, change and remove steps), then apply it to the latest version by the
    engine's ``configure_latest``: a change of order, names, approvers or unlock conditions resets its approvals;
    due dates and restart switches keep them. Returns ``{"reset": bool, "changed": bool}``.
    """
    approval = _lock(approval)
    steps = current_steps(approval)
    existing_by_id = {str(step.id): step for step in steps}
    cleaned = _clean_steps(approval, payload, existing_by_id)
    wanted = _engine_steps(cleaned)
    try:
        engine.validate_workflow(wanted)
    except engine.WorkflowError as error:
        raise ApprovalRequestError(error.code, error.message)

    before = [step_dict(step) for step in steps]
    latest = latest_version(approval)

    # Write the steps: new ones first, so conditions on them can be stored
    refs = {}
    for index, entry in enumerate(cleaned):
        sort_order = (index + 1) * 10000
        if entry["ref"].startswith("new:"):
            step = _create_step(
                approval,
                name=entry["name"],
                approver_id=entry["approver_id"],
                due=entry["due"],
                mode=entry["mode"],
                restart=entry["restart"],
                sort_order=sort_order,
                actor=actor,
            )
        else:
            step = existing_by_id[entry["ref"]]
            sub_item = step.issue
            _set_approver(sub_item, step.approver_id, entry["approver_id"])
            if sub_item.name != entry["name"] or sub_item.target_date != entry["due"]:
                sub_item.name = entry["name"]
                sub_item.target_date = entry["due"]
                sub_item.save()
            step.name = entry["name"]
            step.approver_id = entry["approver_id"]
            step.unlock_mode = entry["mode"]
            step.restart_on_new_version = entry["restart"]
            step.sort_order = sort_order
            step.save()
        refs[entry["ref"]] = step
    for entry, engine_step in zip(cleaned, wanted):
        refs[entry["ref"]].depends_on.set([refs[ref] for ref in engine_step["depends_on"]])

    removed = [step for step_id, step in existing_by_id.items() if step_id not in refs]
    for step in removed:
        # The step leaves the workflow; older versions keep it in their snapshots and decisions
        step.delete()
        step.issue.delete()

    new_steps = current_steps(approval)
    state = engine_state(approval, steps=new_steps, latest=latest)
    after = [step_dict(step) for step in new_steps]
    reset = engine.configure_latest(state, after)
    changed = before != after

    if latest is not None:
        latest_dict = state["versions"][-1]
        latest.workflow_snapshot = latest_dict["workflow"]
        if reset:
            ApprovalDecision.all_objects.filter(version=latest).delete()
            latest.review_blocked = False
            latest.approved_at = None
            latest.approved_by = None
        latest.save()

    if changed:
        record(
            approval,
            ApprovalEventVerb.WORKFLOW_CHANGED,
            actor,
            version=latest,
            payload={"before": before, "after": after, "removed_step_ids": [str(step.id) for step in removed]},
            comment="changed the approval workflow",
        )
    if reset:
        record(
            approval,
            ApprovalEventVerb.APPROVALS_RESET,
            actor,
            version=latest,
            payload={"number": latest.number},
            comment="reset the approvals of the latest version",
        )
    sync_states(approval, actor, state=state, steps=new_steps)
    return {"reset": reset, "changed": changed}


# --- Versions ------------------------------------------------------------------------------------------------------


def add_version(approval, document_version, actor) -> ApprovalVersion:
    """
    Send a document version for approval as the next version (the engine's ``start_version``): steps with restart
    on need approval again, a step with restart off keeps its approval when its name, approver and unlock
    conditions are unchanged. A request for corrections ends with it.
    """
    approval = _lock(approval)
    document = document_version.document
    if document.issue_id != approval.issue_id:
        raise ApprovalRequestError("other_work_item", "The document belongs to another work item.")
    if approval.document_id and document.id != approval.document_id:
        raise ApprovalRequestError(
            "other_document", "Every version of an acceptance must be a version of the same document."
        )
    if document_version.purged_at is not None:
        raise ApprovalRequestError("file_removed", "The file of this document version was removed.", 409)
    if document_version.checksum_status == ChecksumStatus.MISMATCH:
        raise ApprovalRequestError(
            "checksum_mismatch", "The stored bytes of this document version do not match what was uploaded."
        )
    previous = latest_version(approval)
    if previous is not None and previous.document_version is not None:
        if document_version.number <= previous.document_version.number:
            raise ApprovalRequestError(
                "version_not_newer", "Send a newer version of the document than the one already in approval."
            )

    steps = current_steps(approval)
    # a withdrawn version keeps its number, so the next one is numbered after every version there is
    number = (ApprovalVersion.objects.filter(approval=approval).aggregate(top=Max("number"))["top"] or 0) + 1
    try:
        new = engine.start_version([step_dict(step) for step in steps], version_dict(previous), number)
    except engine.WorkflowError as error:
        raise ApprovalRequestError(error.code, error.message)

    now = timezone.now()
    version = ApprovalVersion.objects.create(
        approval=approval,
        number=number,
        document_version=document_version,
        workflow_snapshot=new["workflow"],
        approved_at=now if new["approved"] else None,
        project_id=approval.project_id,
        workspace_id=approval.workspace_id,
    )
    ApprovalDecision.objects.bulk_create(
        [
            ApprovalDecision(
                version=version,
                step_id=carried["step_id"],
                decided_by_id=carried["author"],
                decided_at=datetime.datetime.fromisoformat(carried["date"]),
                carried=True,
                source_version=carried["source_version"],
                carried_from_version=carried["carried_from_version"],
                project_id=approval.project_id,
                workspace_id=approval.workspace_id,
            )
            for carried in new["approvals"]
        ]
    )
    approval.document = document
    approval.current_version = version
    approval.save(update_fields=["document", "current_version", "updated_at"])
    record(
        approval,
        ApprovalEventVerb.VERSION_ADDED,
        actor,
        version=version,
        payload={
            "number": number,
            "document_version_id": str(document_version.id),
            "document_version_number": document_version.number,
            "kept": len(new["approvals"]),
            "steps": len(new["workflow"]),
        },
        comment=f"added version {number} for approval",
    )
    if new["approved"]:
        record(approval, ApprovalEventVerb.APPROVED, actor, version=version, payload={"number": number})
    sync_states(approval, actor, steps=steps)
    # C5: the steps that need approval on the new version (carried decisions excepted), and the end of it all
    carried_ids = {carried["step_id"] for carried in new["approvals"]}
    needing = [step["id"] for step in new["workflow"] if step["id"] not in carried_ids]
    events = [{"event": EVENT_VERSION_ADDED, "step_ids": needing}]
    if new["approved"]:
        events.append({"event": EVENT_APPROVED, "step_ids": []})
    queue_approval_notifications(approval, actor, version, events)
    return version


# --- Decisions -----------------------------------------------------------------------------------------------------


def approve_step(approval, step, actor, version_number=None) -> ApprovalDecision:
    """
    Approve one step on the latest version (the engine's ``approve_next``). Only the step's approver may; the step
    must be available when the decision is saved. ``version_number``, when given, must be the latest version.
    """
    approval = _lock(approval)
    if step.approver_id != actor.id:
        raise ApprovalRequestError("not_approver", "Only the approver of this step can approve it.", 403)
    latest = latest_version(approval)
    if latest is None:
        raise ApprovalRequestError("no_version", "Add a version of the document first.")
    if version_number is not None and int(version_number) != latest.number:
        raise ApprovalRequestError("not_latest_version", "Approvals are possible only on the latest version.")
    state = engine_state(approval, latest=latest)
    version = state["versions"][-1]
    now = timezone.now()
    available_before = {available["id"] for available in engine.available_approvals(version)}
    try:
        engine.approve_next(version, str(step.id), now.isoformat())
    except engine.WorkflowError as error:
        raise ApprovalRequestError(error.code, error.message, 409)
    decision = ApprovalDecision.objects.create(
        version=latest,
        step=step,
        decided_by=actor,
        decided_at=now,
        carried=False,
        source_version=latest.number,
        project_id=approval.project_id,
        workspace_id=approval.workspace_id,
    )
    record(
        approval,
        ApprovalEventVerb.STEP_APPROVED,
        actor,
        version=latest,
        payload={"step_id": str(step.id), "step_name": step.name, "number": latest.number},
        comment=f"approved {step.name}",
    )
    if version["approved"]:
        latest.approved_at = now
        latest.approved_by = actor
        latest.save(update_fields=["approved_at", "approved_by", "updated_at"])
        record(approval, ApprovalEventVerb.APPROVED, actor, version=latest, payload={"number": latest.number})
    sync_states(approval, actor, state=state)
    # C5: the steps this decision made available, and the end of it all
    unlocked = [
        available["id"] for available in engine.available_approvals(version) if available["id"] not in available_before
    ]
    events = [{"event": EVENT_STEP_APPROVED, "step_ids": [str(step.id)]}]
    if unlocked:
        events.append({"event": EVENT_STEP_UNLOCKED, "step_ids": unlocked})
    if version["approved"]:
        events.append({"event": EVENT_APPROVED, "step_ids": []})
    queue_approval_notifications(approval, actor, latest, events)
    return decision


def request_corrections(approval, actor, comment) -> CorrectionRequest:
    """
    Pause the approvals of the latest version until a new version is added. Decision 2 of the roadmap: an owner or
    the approver of a currently available step may, with a comment or at least one open annotation on the version.
    """
    approval = _lock(approval)
    latest = latest_version(approval)
    if latest is None:
        raise ApprovalRequestError("no_version", "Add a version of the document first.")
    state = engine_state(approval, latest=latest)
    if latest.review_blocked:
        raise ApprovalRequestError(
            "review_blocked", "Corrections were already requested; add a corrected version first.", 409
        )
    if not can_request_corrections(approval, actor, state):
        raise ApprovalRequestError(
            "not_allowed",
            "Only an owner of the acceptance or the approver of a step that can be approved now can request "
            "corrections.",
            403,
        )
    comment = str(comment or "").strip()
    if len(comment) > MAX_COMMENT_LENGTH:
        raise ApprovalRequestError("comment_too_long", f"A comment has at most {MAX_COMMENT_LENGTH} characters.")
    if not comment and open_annotation_count(latest) == 0:
        raise ApprovalRequestError(
            "comment_required", "Describe the corrections, or add an annotation to the version first."
        )
    try:
        engine.request_corrections(state, state["versions"][-1])
    except engine.WorkflowError as error:
        raise ApprovalRequestError(error.code, error.message, 409)
    latest.review_blocked = True
    latest.save(update_fields=["review_blocked", "updated_at"])
    correction = CorrectionRequest.objects.create(
        version=latest,
        requested_by=actor,
        comment=comment,
        project_id=approval.project_id,
        workspace_id=approval.workspace_id,
    )
    record(
        approval,
        ApprovalEventVerb.CORRECTIONS_REQUESTED,
        actor,
        version=latest,
        payload={"number": latest.number, "comment": comment},
        comment=f"requested corrections to version {latest.number}",
    )
    sync_states(approval, actor, state=state)
    queue_approval_notifications(
        approval,
        actor,
        latest,
        [{"event": EVENT_CORRECTIONS_REQUESTED, "step_ids": [], "correction_id": str(correction.id)}],
    )
    return correction
