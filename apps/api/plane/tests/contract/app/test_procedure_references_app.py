# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Procedure references (A4): the project switch, the two seeded properties, the chip data, the filters and copying.

The procedure in these tests is made up (`Demo` style): steps 1.1 and 1.2, forms F-01 and F-02.
"""

import json
from unittest import mock

import pytest
from django.core.cache import cache
from rest_framework import status

from plane.bgtasks.project_copy_task import copy_project_work_items
from plane.db.models import (
    Issue,
    IssuePropertyValue,
    IssueType,
    IssueTypeProperty,
    Profile,
    Project,
    ProjectCopyJob,
    ProjectIssueType,
    ProjectMember,
    State,
)
from plane.utils.procedure_references import FORM_REF_KEY, NO_DEFAULT_TYPE_CODE, PROCEDURE_REF_KEY

ADMIN = 20


@pytest.fixture
def task_type(db, workspace, create_user):
    return IssueType.objects.create(workspace=workspace, name="Task", created_by=create_user)


@pytest.fixture
def project(db, workspace, create_user, task_type):
    project = Project.objects.create(
        name="Demo rollout", identifier="DEMO", workspace=workspace, created_by=create_user, is_issue_type_enabled=True
    )
    ProjectMember.objects.create(project=project, member=create_user, workspace=workspace, role=ADMIN, is_active=True)
    state = State.objects.create(
        name="Todo", group="unstarted", color="#fff", project=project, workspace=workspace, default=True
    )
    project.default_state = state
    project.save()
    ProjectIssueType.objects.create(
        project=project, workspace=workspace, issue_type=task_type, level=0, is_default=True
    )
    return project


def project_url(project):
    return f"/api/workspaces/{project.workspace.slug}/projects/{project.id}/"


def references_url(project):
    return f"/api/workspaces/{project.workspace.slug}/projects/{project.id}/procedure-references/"


def turn_on(client, project):
    return client.patch(project_url(project), {"is_procedure_reference_enabled": True}, format="json")


def make_issue(project, author, name, issue_type):
    issue = Issue(name=name, project=project, workspace=project.workspace, state=project.default_state, type=issue_type)
    issue.save(created_by_id=author.id)
    return issue


def keyed_properties(issue_type):
    return {
        prop.key: prop
        for prop in IssueTypeProperty.objects.filter(issue_type=issue_type, key__isnull=False, deleted_at__isnull=True)
    }


def set_value(issue, prop, value):
    IssuePropertyValue.objects.create(
        issue=issue, property=prop, value=value, project=issue.project, workspace=issue.workspace
    )


@pytest.mark.contract
@pytest.mark.django_db
class TestProcedureReferenceSwitch:
    def test_turning_on_adds_both_properties_in_the_language_of_the_person(
        self, session_client, project, task_type, create_user
    ):
        profile, _ = Profile.objects.get_or_create(user=create_user)
        profile.language = "pl"
        profile.save()

        response = turn_on(session_client, project)

        assert response.status_code == status.HTTP_200_OK, response.data
        assert response.data["is_procedure_reference_enabled"] is True
        props = keyed_properties(task_type)
        assert props[PROCEDURE_REF_KEY].title == "Punkt procedury"
        assert props[FORM_REF_KEY].title == "Formularz"
        assert {prop.property_type for prop in props.values()} == {"text"}

    def test_a_language_without_titles_gets_english(self, session_client, project, task_type, create_user):
        profile, _ = Profile.objects.get_or_create(user=create_user)
        profile.language = "xx"
        profile.save()

        assert turn_on(session_client, project).status_code == status.HTTP_200_OK
        assert keyed_properties(task_type)[FORM_REF_KEY].title == "Form"

    def test_turning_on_again_adds_nothing_and_revives_a_switched_off_property(
        self, session_client, project, task_type
    ):
        assert turn_on(session_client, project).status_code == status.HTTP_200_OK
        form = keyed_properties(task_type)[FORM_REF_KEY]
        form.is_active = False
        form.title = "Form or system"
        form.save()
        session_client.patch(project_url(project), {"is_procedure_reference_enabled": False}, format="json")

        assert turn_on(session_client, project).status_code == status.HTTP_200_OK

        assert IssueTypeProperty.objects.filter(issue_type=task_type, deleted_at__isnull=True).count() == 2
        form.refresh_from_db()
        assert form.is_active is True
        assert form.title == "Form or system"

    def test_a_text_property_with_one_of_the_titles_is_adopted(self, session_client, project, task_type, workspace):
        existing = IssueTypeProperty.objects.create(
            workspace=workspace, issue_type=task_type, title="Formularz", property_type="text"
        )

        assert turn_on(session_client, project).status_code == status.HTTP_200_OK

        existing.refresh_from_db()
        assert existing.key == FORM_REF_KEY
        assert IssueTypeProperty.objects.filter(issue_type=task_type, deleted_at__isnull=True).count() == 2

    def test_a_title_taken_by_another_kind_of_property_gets_a_number(
        self, session_client, project, task_type, workspace
    ):
        IssueTypeProperty.objects.create(
            workspace=workspace, issue_type=task_type, title="Form", property_type="dropdown", options=["A"]
        )

        assert turn_on(session_client, project).status_code == status.HTTP_200_OK

        assert keyed_properties(task_type)[FORM_REF_KEY].title == "Form (2)"

    def test_a_project_without_a_default_type_is_refused(self, session_client, project, task_type):
        ProjectIssueType.objects.filter(project=project).update(is_default=False)

        response = turn_on(session_client, project)

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert NO_DEFAULT_TYPE_CODE in str(response.data["error_code"])
        project.refresh_from_db()
        assert project.is_procedure_reference_enabled is False
        assert not keyed_properties(task_type)

    def test_a_project_without_work_item_types_is_refused(self, session_client, project):
        Project.objects.filter(pk=project.pk).update(is_issue_type_enabled=False)

        assert turn_on(session_client, project).status_code == status.HTTP_400_BAD_REQUEST

    def test_the_type_form_keeps_the_key_and_cannot_set_one(self, session_client, project, task_type, workspace):
        assert turn_on(session_client, project).status_code == status.HTTP_200_OK
        props = keyed_properties(task_type)

        response = session_client.patch(
            f"/api/workspaces/{workspace.slug}/issue-types/{task_type.id}/",
            {
                "properties": [
                    {"id": str(props[PROCEDURE_REF_KEY].id), "title": "Step", "property_type": "text"},
                    {"id": str(props[FORM_REF_KEY].id), "title": "Form", "property_type": "text"},
                    {"title": "Note", "property_type": "text", "key": PROCEDURE_REF_KEY},
                ]
            },
            format="json",
        )

        assert response.status_code == status.HTTP_200_OK, response.data
        after = keyed_properties(task_type)
        assert after[PROCEDURE_REF_KEY].id == props[PROCEDURE_REF_KEY].id
        assert after[PROCEDURE_REF_KEY].title == "Step"
        assert IssueTypeProperty.objects.get(issue_type=task_type, title="Note", deleted_at__isnull=True).key is None


@pytest.mark.contract
@pytest.mark.django_db
class TestProcedureOnTheProject:
    def test_version_and_link_are_saved_trimmed(self, session_client, project):
        response = session_client.patch(
            project_url(project),
            {"procedure_version": " 8 ", "procedure_url": " https://docs.example.com/demo-procedure "},
            format="json",
        )

        assert response.status_code == status.HTTP_200_OK, response.data
        project.refresh_from_db()
        assert project.procedure_version == "8"
        assert project.procedure_url == "https://docs.example.com/demo-procedure"

    @pytest.mark.parametrize(
        "url", ["javascript:alert(1)", "ftp://docs.example.com/demo", "docs.example.com/demo", "https://"]
    )
    def test_a_link_that_is_not_http_is_refused(self, session_client, project, url):
        response = session_client.patch(project_url(project), {"procedure_url": url}, format="json")

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "procedure_url" in response.data
        project.refresh_from_db()
        assert project.procedure_url is None

    def test_an_empty_link_clears_it(self, session_client, project):
        Project.objects.filter(pk=project.pk).update(procedure_url="https://docs.example.com/demo")

        response = session_client.patch(project_url(project), {"procedure_url": ""}, format="json")

        assert response.status_code == status.HTTP_200_OK, response.data
        project.refresh_from_db()
        assert project.procedure_url is None


@pytest.mark.contract
@pytest.mark.django_db
class TestReferencesAndFilters:
    @pytest.fixture
    def items(self, session_client, project, task_type, workspace, create_user):
        assert turn_on(session_client, project).status_code == status.HTTP_200_OK
        props = keyed_properties(task_type)
        first = make_issue(project, create_user, "Collect the data", task_type)
        second = make_issue(project, create_user, "Approve the data", task_type)
        third = make_issue(project, create_user, "Without a form", task_type)
        set_value(first, props[PROCEDURE_REF_KEY], "1.1")
        set_value(first, props[FORM_REF_KEY], "F-01")
        set_value(second, props[PROCEDURE_REF_KEY], "1.2")
        # Stored as typed; the chip and the filter compare the trimmed text
        set_value(second, props[FORM_REF_KEY], " F-02 ")
        set_value(third, props[FORM_REF_KEY], "  ")
        # A value of a property of another type is hidden, as it is everywhere else
        other_type = IssueType.objects.create(workspace=workspace, name="Bug", created_by=create_user)
        other = make_issue(project, create_user, "Other type", other_type)
        set_value(other, props[FORM_REF_KEY], "F-01")
        return {"first": first, "second": second, "third": third, "other": other}

    def test_the_references_of_the_project(self, session_client, project, items):
        response = session_client.get(references_url(project))

        assert response.status_code == status.HTTP_200_OK
        assert response.data["enabled"] is True
        assert response.data["references"] == {
            str(items["first"].id): {PROCEDURE_REF_KEY: "1.1", FORM_REF_KEY: "F-01"},
            str(items["second"].id): {PROCEDURE_REF_KEY: "1.2", FORM_REF_KEY: "F-02"},
        }

    def test_no_references_while_the_feature_is_off(self, session_client, project, items):
        Project.objects.filter(pk=project.pk).update(is_procedure_reference_enabled=False)

        response = session_client.get(references_url(project))

        assert response.data == {"enabled": False, "references": {}}

    def _names(self, client, project, **filters):
        url = f"/api/workspaces/{project.workspace.slug}/projects/{project.id}/issues/"
        response = client.get(url, {"filters": json.dumps(filters)})
        assert response.status_code == status.HTTP_200_OK, response.data
        return sorted(row["name"] for row in response.data["results"])

    def test_filter_by_form(self, session_client, project, items):
        assert self._names(session_client, project, form_ref__in="F-01") == ["Collect the data"]
        assert self._names(session_client, project, form_ref__in="F-01,F-02") == [
            "Approve the data",
            "Collect the data",
        ]

    def test_filter_by_procedure_step(self, session_client, project, items):
        assert self._names(session_client, project, procedure_ref__in="1.2") == ["Approve the data"]
        assert self._names(session_client, project, procedure_ref="1.1") == ["Collect the data"]


@pytest.mark.contract
@pytest.mark.django_db
class TestDuplicatingAProcedureTemplate:
    @pytest.fixture(autouse=True)
    def isolate(self):
        cache.clear()
        with mock.patch.object(copy_project_work_items, "delay"):
            yield

    def test_the_copy_keeps_the_procedure_and_the_references(
        self, session_client, project, task_type, workspace, create_user
    ):
        assert turn_on(session_client, project).status_code == status.HTTP_200_OK
        Project.objects.filter(pk=project.pk).update(
            procedure_version="8", procedure_url="https://docs.example.com/demo-procedure"
        )
        props = keyed_properties(task_type)
        item = make_issue(project, create_user, "Collect the data", task_type)
        set_value(item, props[PROCEDURE_REF_KEY], "1.1")
        set_value(item, props[FORM_REF_KEY], "F-01")

        response = session_client.post(
            f"/api/workspaces/{workspace.slug}/projects/{project.id}/duplicate/",
            {"include": {"work_items": True}},
            format="json",
        )
        assert response.status_code == status.HTTP_201_CREATED, response.data
        copy = Project.objects.get(pk=response.data["id"])
        assert copy.is_procedure_reference_enabled is True
        assert copy.procedure_version == "8"
        assert copy.procedure_url == "https://docs.example.com/demo-procedure"

        job = ProjectCopyJob.objects.get(target_project_id=copy.id)
        copy_project_work_items(str(job.id))

        copied = Issue.objects.get(project=copy, name="Collect the data")
        values = {row.property.key: row.value for row in IssuePropertyValue.objects.filter(issue=copied)}
        assert values == {PROCEDURE_REF_KEY: "1.1", FORM_REF_KEY: "F-01"}
        references = session_client.get(references_url(copy)).data["references"]
        assert references == {str(copied.id): {PROCEDURE_REF_KEY: "1.1", FORM_REF_KEY: "F-01"}}
