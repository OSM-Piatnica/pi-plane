# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Date modes and external wait (SPEC-03): a rule that compares an estimated finish warns instead of refusing."""

import json
from datetime import date
from unittest import mock

import pytest
from rest_framework import status

from plane.db.models import Issue, IssueRelation, Project, ProjectMember, State

ACTIVITY = "plane.utils.issue_reschedule.issue_activity.delay"


@pytest.fixture
def project(db, workspace, create_user):
    # calendar days: the project has no weekend
    project = Project.objects.create(
        name="Modes", identifier="MOD", workspace=workspace, created_by=create_user, weekend_days=[]
    )
    ProjectMember.objects.create(project=project, member=create_user, role=20, is_active=True)
    State.objects.create(name="Todo", project=project, workspace=workspace, group="unstarted", default=True)
    return project


def item(project, name, start=None, finish=None, mode="both", due=None, wait=False):
    return Issue.objects.create(
        name=name,
        workspace=project.workspace,
        project=project,
        start_date=start,
        finish_date=finish,
        target_date=due,
        date_mode=mode,
        is_external_wait=wait,
    )


def blocked_by(project, successor, predecessor):
    return IssueRelation.objects.create(
        issue=successor,
        related_issue=predecessor,
        relation_type="blocked_by",
        project=project,
        workspace=project.workspace,
    )


def patch(client, project, issue, data):
    url = f"/api/workspaces/{project.workspace.slug}/projects/{project.id}/issues/{issue.id}/"
    with (
        mock.patch("plane.app.views.issue.base.issue_activity"),
        mock.patch("plane.app.views.issue.base.model_activity"),
        mock.patch(ACTIVITY),
    ):
        return client.patch(url, data, format="json")


def drag(client, project, updates, **flags):
    url = f"/api/workspaces/{project.workspace.slug}/projects/{project.id}/issue-dates/"
    with mock.patch("plane.app.views.issue.base.issue_activity"), mock.patch(ACTIVITY):
        return client.post(url, {"updates": updates, **flags}, format="json")


def code(response):
    value = response.json()["error_code"]
    return value[0] if isinstance(value, list) else value


def dates(issue):
    issue.refresh_from_db()
    return issue.start_date, issue.finish_date


@pytest.mark.contract
@pytest.mark.django_db
class TestStartKnown:
    def test_a_longer_estimate_is_saved_with_a_warning_and_moves_nothing(self, session_client, project):
        wait = item(project, "supplier", date(2026, 1, 1), date(2026, 1, 10), mode="start_known")
        after = item(project, "after", date(2026, 1, 11), date(2026, 1, 20))
        blocked_by(project, after, wait)

        response = patch(session_client, project, wait, {"finish_date": "2026-01-14"})

        assert response.status_code == status.HTTP_200_OK, response.content
        warnings = response.json()["relation_warnings"]
        assert [(w["warning_code"], w["relation_type"], w["issue_ref"], w["related_ref"]) for w in warnings] == [
            ("relation_date_estimate", "blocking", f"MOD-{wait.sequence_id}", f"MOD-{after.sequence_id}")
        ]
        assert dates(wait) == (date(2026, 1, 1), date(2026, 1, 14))
        assert dates(after) == (date(2026, 1, 11), date(2026, 1, 20))

    def test_the_same_change_in_mode_both_is_offered_with_the_shift(self, session_client, project):
        first = item(project, "first", date(2026, 1, 1), date(2026, 1, 10))
        after = item(project, "after", date(2026, 1, 11), date(2026, 1, 20))
        blocked_by(project, after, first)

        response = patch(session_client, project, first, {"finish_date": "2026-01-14"})

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert code(response) == "relation_reschedule_available"

    def test_the_start_stays_firm(self, session_client, project):
        first = item(project, "first", date(2026, 1, 1), date(2026, 1, 10))
        wait = item(project, "supplier", date(2026, 1, 11), date(2026, 1, 20), mode="start_known")
        blocked_by(project, wait, first)

        response = patch(session_client, project, wait, {"start_date": "2026-01-05"})

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert code(response) == "relation_date_conflict"

    def test_a_shift_stops_at_an_estimated_finish(self, session_client, project):
        # a pushes the start of b (firm); b's estimated finish then overlaps c, which is not pushed
        a = item(project, "a", date(2026, 1, 1), date(2026, 1, 10))
        b = item(project, "b", date(2026, 1, 11), date(2026, 1, 15), mode="start_known")
        c = item(project, "c", date(2026, 1, 16), date(2026, 1, 20))
        blocked_by(project, b, a)
        blocked_by(project, c, b)

        response = patch(session_client, project, a, {"finish_date": "2026-01-12"})

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        body = response.json()
        assert body["error_code"] == "relation_reschedule_available"
        assert [shift["id"] for shift in body["shifts"]] == [str(b.id)]

    def test_switching_back_to_both_with_a_broken_rule_is_refused(self, session_client, project):
        wait = item(project, "supplier", date(2026, 1, 1), date(2026, 1, 14), mode="start_known")
        after = item(project, "after", date(2026, 1, 11), date(2026, 1, 20))
        blocked_by(project, after, wait)

        response = patch(session_client, project, wait, {"date_mode": "both"})

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert code(response) == "relation_date_conflict"
        wait.refresh_from_db()
        assert wait.date_mode == "start_known"

    def test_switching_to_start_known_lets_a_broken_rule_through_with_a_warning(self, session_client, project):
        first = item(project, "first", date(2026, 1, 1), date(2026, 1, 14))
        after = item(project, "after", date(2026, 1, 11), date(2026, 1, 20))
        blocked_by(project, after, first)

        response = patch(session_client, project, first, {"date_mode": "start_known"})

        assert response.status_code == status.HTTP_200_OK, response.content
        assert len(response.json()["relation_warnings"]) == 1

    def test_an_unknown_mode_is_refused(self, session_client, project):
        first = item(project, "first", date(2026, 1, 1), date(2026, 1, 14))
        response = patch(session_client, project, first, {"date_mode": "sometimes"})
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_a_timeline_drag_warns_too(self, session_client, project):
        wait = item(project, "supplier", date(2026, 1, 1), date(2026, 1, 10), mode="start_known")
        after = item(project, "after", date(2026, 1, 11), date(2026, 1, 20))
        blocked_by(project, after, wait)

        response = drag(session_client, project, [{"id": str(wait.id), "finish_date": "2026-01-14"}])

        assert response.status_code == status.HTTP_200_OK, response.content
        assert [w["relation_type"] for w in response.json()["relation_warnings"]] == ["blocking"]
        assert dates(wait) == (date(2026, 1, 1), date(2026, 1, 14))


@pytest.mark.contract
@pytest.mark.django_db
class TestFieldsAndFilter:
    def list_names(self, client, project, filters=None):
        url = f"/api/workspaces/{project.workspace.slug}/projects/{project.id}/issues/"
        response = client.get(url, {"filters": json.dumps(filters)} if filters else {})
        assert response.status_code == status.HTTP_200_OK, response.content
        return response.data["results"]

    def test_the_list_carries_mode_and_wait(self, session_client, project):
        item(project, "supplier", mode="start_known", wait=True)
        rows = self.list_names(session_client, project)
        assert [(row["date_mode"], row["is_external_wait"]) for row in rows] == [("start_known", True)]

    def test_the_filter_finds_the_waits_on_external_parties(self, session_client, project):
        item(project, "supplier", wait=True)
        item(project, "own work")
        waits = self.list_names(session_client, project, {"is_external_wait": True})
        assert [row["name"] for row in waits] == ["supplier"]
        others = self.list_names(session_client, project, {"is_external_wait__exact": False})
        assert [row["name"] for row in others] == ["own work"]

    def test_the_flags_can_be_set(self, session_client, project):
        own = item(project, "own work")
        response = patch(session_client, project, own, {"is_external_wait": True, "date_mode": "deadline_known"})
        assert response.status_code in (status.HTTP_200_OK, status.HTTP_204_NO_CONTENT), response.content
        own.refresh_from_db()
        assert (own.is_external_wait, own.date_mode) == (True, "deadline_known")


@pytest.mark.contract
@pytest.mark.django_db
class TestLatestStartForDue:
    def test_the_analysis_gives_the_latest_start_that_meets_the_due_date(self, session_client, project):
        late = item(
            project, "samples", date(2026, 1, 5), date(2026, 1, 7), mode="deadline_known", due=date(2026, 1, 20)
        )
        url = f"/api/workspaces/{project.workspace.slug}/projects/{project.id}/schedule-analysis/"
        response = session_client.get(url)
        assert response.status_code == status.HTTP_200_OK, response.content
        # 3 days that end on 20 January start on 18 January
        assert response.json()["items"][str(late.id)]["latest_start_for_due"] == "2026-01-18"
