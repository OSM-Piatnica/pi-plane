# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""
The remark endpoints of document versions (C3): adding remarks and replies, editing, resolving, reopening and
removing them, who may do what, read-only older versions, the work item activity, and the open-remark count that
acceptance asks.
"""

import json
from types import SimpleNamespace
from unittest import mock

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from plane.db.models import (
    Document,
    DocumentAnnotation,
    DocumentVersion,
    Issue,
    Project,
    ProjectMember,
    State,
    User,
    WorkspaceMember,
)
from plane.utils.document_annotations import has_open_annotations, open_annotation_count

ADMIN, MEMBER, GUEST = 20, 15, 5


@pytest.fixture(autouse=True)
def activity(db):
    with (
        mock.patch("plane.app.views.document.annotation.issue_activity.delay") as delay,
        mock.patch("plane.db.mixins.soft_delete_related_objects.delay"),
    ):
        yield delay


@pytest.fixture
def project(workspace, create_user):
    project = Project.objects.create(name="Packaging", identifier="PACK", workspace=workspace, created_by=create_user)
    ProjectMember.objects.create(project=project, member=create_user, role=ADMIN, is_active=True)
    State.objects.create(
        name="Todo", group="unstarted", color="#fff", project=project, workspace=workspace, default=True
    )
    return project


@pytest.fixture
def issue(project):
    return Issue.objects.create(
        name="Label", project=project, workspace=project.workspace, state=State.objects.get(project=project)
    )


def _document(project, issue=None, mime_type="application/pdf", versions=1, name="Box.pdf"):
    document = Document.objects.create(project=project, issue=issue, name=name, mime_type=mime_type, provider="native")
    for number in range(1, versions + 1):
        DocumentVersion.objects.create(
            project=project,
            document=document,
            number=number,
            mime_type=mime_type,
            size=10,
            uploaded_at=timezone.now(),
        )
    return document


@pytest.fixture
def document(project, issue):
    return _document(project, issue)


def _person(workspace, project, email, role):
    user = User.objects.create(email=email, username=email)
    WorkspaceMember.objects.create(workspace=workspace, member=user, role=role)
    ProjectMember.objects.create(project=project, member=user, role=role, workspace=workspace, is_active=True)
    return user


def _client(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def _url(document, number=1, suffix=""):
    project = document.project
    return (
        f"/api/workspaces/{project.workspace.slug}/projects/{project.id}/documents/{document.id}"
        f"/versions/{number}/annotations/{suffix}"
    )


def _add(client, document, number=1, **body):
    body.setdefault("kind", "pin")
    body.setdefault("page", 1)
    body.setdefault("body", "Logo too small")
    if body["kind"] in ("pin", "rect"):
        body.setdefault("x", 0.5)
        body.setdefault("y", 0.25)
    if body["kind"] == "rect":
        body.setdefault("w", 0.2)
        body.setdefault("h", 0.1)
    return client.post(_url(document, number), body, format="json")


@pytest.mark.contract
class TestAdding:
    def test_a_member_adds_remarks_of_every_kind(self, session_client, create_user, document):
        for kind in ("page", "pin", "rect"):
            response = _add(session_client, document, kind=kind)
            assert response.status_code == 201, response.data
            assert response.data["kind"] == kind
            assert response.data["author"] == create_user.id
            assert response.data["resolved_at"] is None
        area = DocumentAnnotation.objects.get(kind="rect")
        assert (area.x, area.y, area.w, area.h) == (0.5, 0.25, 0.2, 0.1)
        assert DocumentAnnotation.objects.get(kind="page").x == 0

    def test_listing_answers_remarks_and_replies_by_page(self, session_client, document):
        second = _add(session_client, document, page=2).data
        first = _add(session_client, document, page=1).data
        reply = session_client.post(_url(document), {"parent": str(second["id"]), "body": "Agreed"}, format="json")
        assert reply.status_code == 201, reply.data
        assert reply.data["kind"] == "reply"
        assert reply.data["page"] == 2
        response = session_client.get(_url(document))
        assert response.status_code == 200
        assert [row["id"] for row in response.data] == [first["id"], second["id"], reply.data["id"]]
        assert response.data[0]["author_name"]

    def test_a_reply_to_a_reply_or_to_another_version_is_refused(self, session_client, project, document):
        remark = _add(session_client, document).data
        reply = session_client.post(_url(document), {"parent": str(remark["id"]), "body": "Yes"}, format="json").data
        response = session_client.post(_url(document), {"parent": str(reply["id"]), "body": "No"}, format="json")
        assert response.status_code == 404
        assert response.data["error_code"] == "invalid_parent"

    def test_invalid_remarks_are_refused(self, session_client, document):
        assert _add(session_client, document, body="  ").data["error_code"] == "invalid_body"
        assert _add(session_client, document, kind="pin", x=2).data["error_code"] == "invalid_coordinates"
        assert _add(session_client, document, page=0).data["error_code"] == "invalid_page"

    def test_older_versions_are_read_only(self, session_client, project, issue):
        document = _document(project, issue, versions=2)
        response = _add(session_client, document, number=1)
        assert response.status_code == 409
        assert response.data["error_code"] == "version_read_only"
        assert _add(session_client, document, number=2).status_code == 201
        assert session_client.get(_url(document, 1)).status_code == 200

    def test_only_pdfs_take_remarks(self, session_client, project):
        document = _document(project, mime_type="image/png", name="Box.png")
        response = _add(session_client, document)
        assert response.status_code == 400
        assert response.data["error_code"] == "not_annotatable"

    def test_an_unknown_version_is_not_found(self, session_client, document):
        assert session_client.get(_url(document, 9)).status_code == 404

    def test_a_guest_adds_remarks(self, workspace, project, document):
        guest = _person(workspace, project, "guest@example.com", GUEST)
        Project.objects.filter(pk=project.pk).update(guest_view_all_features=True)
        assert _add(_client(guest), document).status_code == 201

    def test_a_restricted_guest_does_not_see_others_work_items_documents(self, workspace, project, document):
        guest = _person(workspace, project, "guest@example.com", GUEST)
        assert _client(guest).get(_url(document)).status_code == 403
        assert _add(_client(guest), document).status_code == 403

    def test_someone_outside_the_project_is_refused(self, workspace, document):
        outsider = User.objects.create(email="out@example.com", username="out@example.com")
        WorkspaceMember.objects.create(workspace=workspace, member=outsider, role=MEMBER)
        assert _client(outsider).get(_url(document)).status_code == 403


@pytest.mark.contract
class TestChanging:
    def test_only_the_author_edits_the_text(self, session_client, workspace, project, document):
        remark = _add(session_client, document).data
        response = session_client.patch(_url(document, suffix=f"{remark['id']}/"), {"body": "Bigger"}, format="json")
        assert response.status_code == 200, response.data
        assert response.data["body"] == "Bigger"
        assert response.data["edited_at"] is not None
        other = _person(workspace, project, "other@example.com", MEMBER)
        response = _client(other).patch(_url(document, suffix=f"{remark['id']}/"), {"body": "x"}, format="json")
        assert response.status_code == 403

    def test_resolve_and_reopen(self, session_client, create_user, workspace, project, document):
        remark = _add(session_client, document).data
        other = _person(workspace, project, "other@example.com", MEMBER)
        response = _client(other).post(_url(document, suffix=f"{remark['id']}/resolve/"))
        assert response.status_code == 200, response.data
        assert response.data["resolved_by"] == other.id
        assert response.data["resolved_at"] is not None
        response = session_client.post(_url(document, suffix=f"{remark['id']}/reopen/"))
        assert response.data["resolved_at"] is None
        assert response.data["resolved_by"] is None

    def test_a_guest_resolves_only_their_own_remarks(self, session_client, workspace, project, document):
        Project.objects.filter(pk=project.pk).update(guest_view_all_features=True)
        guest = _person(workspace, project, "guest@example.com", GUEST)
        others = _add(session_client, document).data
        own = _add(_client(guest), document).data
        assert _client(guest).post(_url(document, suffix=f"{others['id']}/resolve/")).status_code == 403
        assert _client(guest).post(_url(document, suffix=f"{own['id']}/resolve/")).status_code == 200

    def test_a_reply_is_not_resolved(self, session_client, document):
        remark = _add(session_client, document).data
        reply = session_client.post(_url(document), {"parent": str(remark["id"]), "body": "Yes"}, format="json").data
        response = session_client.post(_url(document, suffix=f"{reply['id']}/resolve/"))
        assert response.status_code == 400
        assert response.data["error_code"] == "invalid_kind"

    def test_the_author_or_an_admin_removes_a_remark_with_its_replies(
        self, session_client, workspace, project, document
    ):
        member = _person(workspace, project, "member@example.com", MEMBER)
        other = _person(workspace, project, "other@example.com", MEMBER)
        remark = _add(_client(member), document).data
        session_client.post(_url(document), {"parent": str(remark["id"]), "body": "Yes"}, format="json")
        assert _client(other).delete(_url(document, suffix=f"{remark['id']}/")).status_code == 403
        assert session_client.delete(_url(document, suffix=f"{remark['id']}/")).status_code == 204
        assert DocumentAnnotation.objects.count() == 0
        assert DocumentAnnotation.all_objects.count() == 2

    def test_remarks_of_an_older_version_cannot_be_resolved(self, session_client, project, issue):
        document = _document(project, issue, versions=1)
        remark = _add(session_client, document).data
        DocumentVersion.objects.create(
            project=project,
            document=document,
            number=2,
            mime_type="application/pdf",
            size=1,
            uploaded_at=timezone.now(),
        )
        response = session_client.post(_url(document, suffix=f"{remark['id']}/resolve/"))
        assert response.status_code == 409
        assert response.data["error_code"] == "version_read_only"


@pytest.mark.contract
class TestActivityAndCount:
    def test_changes_go_to_the_work_items_activity(self, session_client, document, issue, activity):
        remark = _add(session_client, document, page=3).data
        session_client.post(_url(document, suffix=f"{remark['id']}/resolve/"))
        actions = [json.loads(call.kwargs["requested_data"])["action"] for call in activity.call_args_list]
        assert actions == ["created", "resolved"]
        first = activity.call_args_list[0].kwargs
        assert first["type"] == "annotation.activity.changed"
        assert first["issue_id"] == str(issue.id)
        assert first["notification"] is False
        assert json.loads(first["requested_data"])["page"] == 3

    def test_a_project_document_writes_no_activity(self, session_client, project, activity):
        document = _document(project)
        assert _add(session_client, document).status_code == 201
        activity.assert_not_called()

    def test_the_open_count_leaves_out_resolved_remarks_and_replies(self, session_client, document):
        version = DocumentVersion.objects.get(document=document)
        assert open_annotation_count(version) == 0
        assert not has_open_annotations(version)
        first = _add(session_client, document).data
        _add(session_client, document, kind="page")
        session_client.post(_url(document), {"parent": str(first["id"]), "body": "Yes"}, format="json")
        assert open_annotation_count(version) == 2
        session_client.post(_url(document, suffix=f"{first['id']}/resolve/"))
        assert open_annotation_count(version.id) == 1
        # what acceptance holds: an approval version pointing at the document version
        assert open_annotation_count(SimpleNamespace(document_version_id=version.id)) == 1
        assert has_open_annotations(version)
