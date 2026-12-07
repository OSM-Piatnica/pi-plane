# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from collections import defaultdict

from plane.db.models import Issue, IssueRelation
from plane.utils.issue_effective_span import EffectiveSpans, is_later
from plane.utils.issue_relation_constraints import (
    STORED_TIMELINE_RELATION_TYPES,
    TIMELINE_RELATION_TYPES,
    date_violation_error,
    dependent_side,
    is_status_transition_allowed,
    is_timeline_relation_satisfied,
    status_violation_error,
)
from plane.utils.issue_relation_mapper import get_inverse_relation
from plane.utils.weekend_days import default_weekend_days
from plane.utils.work_item_date_modes import compares_estimate, date_mode_of, relation_estimate_warning

# Distinguishes "the caller did not mention this date" from "the caller cleared this date",
# because a cleared date lifts the constraint instead of falling back to the stored one.
_UNSET = object()


def issue_display_ref(issue) -> str:
    project = getattr(issue, "project", None)
    identifier = getattr(project, "identifier", None) if project is not None else None
    if identifier and issue.sequence_id is not None:
        return f"{identifier}-{issue.sequence_id}"
    return str(issue.id)


def weekend_days_of(issue):
    """The weekend days of the work item's project; Saturday and Sunday when it has none to read."""
    project = getattr(issue, "project", None)
    days = getattr(project, "weekend_days", None)
    return default_weekend_days() if days is None else days


def compares_estimate_between(relation_type, issue, related, modes=None) -> bool:
    """
    Whether the rule compares a date that is only an estimate in the date mode of either work item
    (``work_item_date_modes``). ``modes`` holds the modes a request is changing to, by work item id.
    """
    modes = modes or {}
    return compares_estimate(
        relation_type,
        date_mode_of(issue, modes.get(str(issue.id))),
        date_mode_of(related, modes.get(str(related.id))),
    )


class RelationWarnings(list):
    """The broken rules that were let through because they compare an estimate, each one once."""

    def add(self, relation_type, issue, related, lag):
        key = frozenset({(str(issue.id), relation_type), (str(related.id), get_inverse_relation(relation_type))})
        if any(entry.get("_key") == key for entry in self):
            return
        warning = relation_estimate_warning(relation_type, issue_display_ref(issue), issue_display_ref(related), lag)
        self.append({**warning, "_key": key})

    def payload(self):
        return [{key: value for key, value in entry.items() if key != "_key"} for entry in self]


def _is_satisfied(
    relation_type, issue, issue_dates, related, related_dates, lag, spans=None, modes=None, warnings=None
):
    """
    Whether the rule holds. With ``spans`` the predecessor counts with its effective span, its own dates widened by
    those of its sub-work items (``issue_effective_span``); the successor always counts with its own dates.

    A broken rule that compares an estimated date (``compares_estimate_between``) counts as kept; it is added to
    ``warnings`` (a ``RelationWarnings``) when one is given.
    """
    if spans is not None:
        if dependent_side(relation_type) == "issue":
            related_dates = spans.span(related, related_dates)
        else:
            issue_dates = spans.span(issue, issue_dates)
    if is_timeline_relation_satisfied(
        relation_type, issue_dates, related_dates, lag, weekend_days_of(issue), weekend_days_of(related)
    ):
        return True
    if compares_estimate_between(relation_type, issue, related, modes):
        if warnings is not None:
            warnings.add(relation_type, issue, related, lag)
        return True
    return False


def _iter_timeline_constraints(issue):
    """
    Yield (relation_type_from_issue_perspective, related_issue, lag_days) for date-bearing relations.
    Only the forward direction is stored, so the reverse rows are inverted on the way out.
    """
    forward = (
        IssueRelation.objects.filter(
            issue_id=issue.id,
            relation_type__in=STORED_TIMELINE_RELATION_TYPES,
        )
        .select_related("related_issue", "related_issue__state", "related_issue__project")
        .iterator()
    )
    for relation in forward:
        yield relation.relation_type, relation.related_issue, relation.lag_days

    reverse = (
        IssueRelation.objects.filter(
            related_issue_id=issue.id,
            relation_type__in=STORED_TIMELINE_RELATION_TYPES,
        )
        .select_related("issue", "issue__state", "issue__project")
        .iterator()
    )
    for relation in reverse:
        yield get_inverse_relation(relation.relation_type), relation.issue, relation.lag_days


def validate_issue_timeline_relations(
    issue,
    *,
    start_date=_UNSET,
    finish_date=_UNSET,
    state_group=None,
    check_dates=True,
    check_status=True,
    date_mode=None,
    warnings=None,
):
    """
    Validate proposed dates / state group against timeline relations.
    Returns an error payload dict, or None when valid.

    ``date_mode`` is the mode the work item is being changed to (None: it keeps its own); rules let through because
    they compare an estimate go to ``warnings``.
    """
    if issue is None or issue.id is None:
        return None

    issue_dates = {
        "start_date": issue.start_date if start_date is _UNSET else start_date,
        "finish_date": issue.finish_date if finish_date is _UNSET else finish_date,
    }
    if state_group is None:
        state_group = getattr(getattr(issue, "state", None), "group", None)

    issue_ref = issue_display_ref(issue)
    modes = {str(issue.id): date_mode} if date_mode is not None else None
    spans = EffectiveSpans()
    if check_dates:
        spans.set_dates(issue.id, issue_dates["start_date"], issue_dates["finish_date"])

    for relation_type, related, lag in _iter_timeline_constraints(issue):
        related_ref = issue_display_ref(related)
        related_dates = {
            "start_date": related.start_date,
            "finish_date": related.finish_date,
        }
        related_group = getattr(getattr(related, "state", None), "group", None)

        if check_dates and not _is_satisfied(
            relation_type, issue, issue_dates, related, related_dates, lag, spans, modes, warnings
        ):
            return date_violation_error(relation_type, issue_ref, related_ref, lag)

        if check_status and state_group is not None:
            if not is_status_transition_allowed(relation_type, state_group, related_group):
                return status_violation_error(relation_type, issue_ref, related_ref)

    if check_dates:
        return validate_ancestor_spans([issue], spans, warnings)
    return None


def validate_ancestor_spans(changed_issues, spans, warnings=None):
    """
    Check the relations of the parents (at any level) of ``changed_issues`` whose effective span the planned dates in
    ``spans`` make later: a sub-work item that now ends after its parent's successor starts breaks that relation.

    Only the relations in which the parent is the predecessor are checked, and only for a parent whose span gets
    later, so a change that keeps or shortens an overrun that was already there is not refused for it. Returns an
    error payload naming the parent, or None.
    """
    changed_ids = {str(issue.id) for issue in changed_issues}
    ancestor_ids = []
    for issue in changed_issues:
        # a work item without a parent has no ancestor: the project's tree is not even loaded
        if getattr(issue, "parent_id", None) is None:
            continue
        for ancestor_id in spans.ancestors(issue):
            if str(ancestor_id) not in changed_ids and ancestor_id not in ancestor_ids:
                ancestor_ids.append(ancestor_id)
    if not ancestor_ids:
        return None

    ancestors = Issue.objects.select_related("state", "project").in_bulk(ancestor_ids)
    for ancestor_id in ancestor_ids:
        ancestor = ancestors.get(ancestor_id)
        if ancestor is None:
            continue
        before, after = spans.stored_span(ancestor), spans.span(ancestor)
        if not (
            is_later(after["start_date"], before["start_date"]) or is_later(after["finish_date"], before["finish_date"])
        ):
            continue
        for relation_type, related, lag in _iter_timeline_constraints(ancestor):
            if dependent_side(relation_type) == "issue":
                continue
            if not is_timeline_relation_satisfied(
                relation_type, after, spans.own_dates(related), lag, (), weekend_days_of(related)
            ):
                if compares_estimate_between(relation_type, ancestor, related):
                    if warnings is not None:
                        warnings.add(relation_type, ancestor, related, lag)
                    continue
                return date_violation_error(relation_type, issue_display_ref(ancestor), issue_display_ref(related), lag)
    return None


def validate_issue_update_payload(issue, attrs, warnings=None):
    """
    Validate serializer attrs (partial update aware) against timeline relations.
    Only runs checks relevant to fields present in attrs. A change of the date mode checks the dates too, since a
    rule that only warned may become one that is enforced.
    """
    if issue is None:
        return None

    check_dates = "start_date" in attrs or "finish_date" in attrs or "date_mode" in attrs
    check_status = "state" in attrs

    if not check_dates and not check_status:
        return None

    start_date = attrs["start_date"] if "start_date" in attrs else issue.start_date
    finish_date = attrs["finish_date"] if "finish_date" in attrs else issue.finish_date

    state_group = None
    if check_status:
        state = attrs.get("state")
        state_group = getattr(state, "group", None)

    return validate_issue_timeline_relations(
        issue,
        start_date=start_date,
        finish_date=finish_date,
        state_group=state_group if check_status else None,
        check_dates=check_dates,
        check_status=check_status,
        date_mode=attrs.get("date_mode"),
        warnings=warnings,
    )


def validate_new_timeline_relation(issue, related_issue, relation_type, lag=0):
    """
    Validate creating a timeline relation between two existing issues.
    `relation_type` is from the API perspective (may be reverse like start_after).
    """
    if relation_type not in TIMELINE_RELATION_TYPES:
        return None

    issue_dates = {"start_date": issue.start_date, "finish_date": issue.finish_date}
    related_dates = {
        "start_date": related_issue.start_date,
        "finish_date": related_issue.finish_date,
    }
    issue_group = getattr(getattr(issue, "state", None), "group", None)
    related_group = getattr(getattr(related_issue, "state", None), "group", None)
    issue_ref = issue_display_ref(issue)
    related_ref = issue_display_ref(related_issue)

    if not _is_satisfied(relation_type, issue, issue_dates, related_issue, related_dates, lag, EffectiveSpans()):
        return date_violation_error(relation_type, issue_ref, related_ref, lag)

    if not is_status_transition_allowed(relation_type, issue_group, related_group):
        return status_violation_error(relation_type, issue_ref, related_ref)

    return None


def _fetch_timeline_constraints(issue_ids):
    """
    Same mapping as `_iter_timeline_constraints`, but for many issues in two queries.
    """
    constraints = defaultdict(list)

    forward = IssueRelation.objects.filter(
        issue_id__in=issue_ids,
        relation_type__in=STORED_TIMELINE_RELATION_TYPES,
    ).select_related("related_issue", "related_issue__project")
    for relation in forward:
        constraints[str(relation.issue_id)].append((relation.relation_type, relation.related_issue, relation.lag_days))

    reverse = IssueRelation.objects.filter(
        related_issue_id__in=issue_ids,
        relation_type__in=STORED_TIMELINE_RELATION_TYPES,
    ).select_related("issue", "issue__project")
    for relation in reverse:
        constraints[str(relation.related_issue_id)].append(
            (get_inverse_relation(relation.relation_type), relation.issue, relation.lag_days)
        )

    return constraints


def validate_issue_dates_batch(updates, issues_by_id, warnings=None):
    """
    Validate a whole batch of date updates against timeline relations.

    Every item in the batch is checked against the *proposed* state of the batch rather than the
    stored one, so moving two linked work items in a single drag is not rejected because one of
    them is still compared against its pre-drag neighbour.

    :param updates: list of dicts with an ``id`` and optional ``start_date`` / ``finish_date``;
        a key that is absent means "leave this date alone"
    :param issues_by_id: the issues of the batch, keyed by their string id
    :return: an error payload dict, or None when the whole batch is valid
    """
    proposed = {}
    for update in updates:
        issue = issues_by_id.get(str(update.get("id")))
        if issue is None:
            continue
        proposed[str(issue.id)] = {
            "start_date": update["start_date"] if "start_date" in update else issue.start_date,
            "finish_date": update["finish_date"] if "finish_date" in update else issue.finish_date,
        }

    if not proposed:
        return None

    spans = EffectiveSpans()
    for issue_id, issue_dates in proposed.items():
        spans.set_dates(issue_id, issue_dates["start_date"], issue_dates["finish_date"])

    constraints = _fetch_timeline_constraints(list(proposed.keys()))

    for issue_id, issue_dates in proposed.items():
        issue_ref = issue_display_ref(issues_by_id[issue_id])

        for relation_type, related, lag in constraints.get(issue_id, []):
            related_dates = proposed.get(
                str(related.id),
                {"start_date": related.start_date, "finish_date": related.finish_date},
            )
            if not _is_satisfied(
                relation_type, issues_by_id[issue_id], issue_dates, related, related_dates, lag, spans, None, warnings
            ):
                return date_violation_error(relation_type, issue_ref, issue_display_ref(related), lag)

    return validate_ancestor_spans([issues_by_id[issue_id] for issue_id in proposed], spans, warnings)


def get_issue_with_timeline_prefetch(issue_id):
    return Issue.objects.select_related("state", "project").filter(pk=issue_id).first()
