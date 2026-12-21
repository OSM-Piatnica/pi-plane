# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""
Removal of the file of a version of an acceptance (C8d) through its endpoint: who may (whoever added the version, a
project admin and a workspace admin while nobody has decided; the admins, with a reason, after), what goes (bytes,
remarks, a document left with no version), what stays (the version as a marker, its decisions, the history) and how the
acceptance moves. Built on the README worked example of ``test_approval_app.py``.
"""

# Imported pytest fixtures are requested by parameter name, which F811 misreads as redefinition.
# ruff: noqa: F811

from unittest import mock

import pytest
from rest_framework import status

from plane.db.models import (
    Approval,
    ApprovalVersion,
    Document,
    DocumentAnnotation,
    DocumentAnnotationKind,
    DocumentVersion,
    FileAsset,
    ProjectMember,
    User,
    WorkspaceMember,
)
from plane.db.models.document import DOCUMENT_ATTACHMENT_SOURCE
from plane.tests.contract.app.test_approval_app import (  # noqa: F401 - the fixtures of the acceptance tests
    _acceptance,
    _add_version,
    _approve_ok,
    _client,
    _no_broker,
    _read,
    _set_worked_example,
    _url,
    acceptance,
    approval_type,
    people,
    project,
)
from plane.tests.document_storage_fake import FakeObjectStorage


@pytest.fixture
def storage():
    """The object storage the native store talks to; every version of the acceptance has an object in it."""
    fake = FakeObjectStorage()
    with mock.patch("plane.settings.storage.get_storage", return_value=fake):
        yield fake


def _keep_bytes(storage):
    for version in DocumentVersion.objects.all():
        key = f"documents/{version.document_id}/{version.number}"
        storage.put(key, b"%PDF")
        DocumentVersion.objects.filter(pk=version.pk).update(storage_key=key, sha256="a" * 64)


def _delete(issue, user, number, reason=None):
    body = {} if reason is None else {"reason": reason}
    return _client(user).post(_url(issue, f"versions/{number}/delete/"), body, format="json")


def _history(issue, user):
    return _client(user).get(_url(issue, "events/")).data


def _remark(issue, number, user, body="The barcode is cut off"):
    document_version = ApprovalVersion.objects.get(approval__issue=issue, number=number).document_version
    return DocumentAnnotation.objects.create(
        document_version=document_version,
        page=1,
        kind=DocumentAnnotationKind.PAGE,
        body=body,
        author=user,
        project=issue.project,
        workspace=issue.workspace,
    )


@pytest.fixture
def workspace_admin(workspace, project):
    """An admin of the workspace who is only a member of the project."""
    user = User.objects.create(email="wsadmin@acceptance.test", username="wsadmin@acceptance.test")
    WorkspaceMember.objects.create(workspace=workspace, member=user, role=20)
    ProjectMember.objects.create(project=project, member=user, role=15, workspace=workspace, is_active=True)
    return user


@pytest.mark.contract
@pytest.mark.django_db
class TestRemovalWithoutDecisions:
    def test_the_file_of_the_only_version_goes_with_its_remarks_and_the_document(self, storage, acceptance, people):
        _set_worked_example(acceptance, people)
        _add_version(acceptance, people, 1)
        _keep_bytes(storage)
        document = Document.objects.get(issue=acceptance)
        asset = FileAsset.objects.create(
            workspace=acceptance.workspace,
            project=acceptance.project,
            issue=acceptance,
            entity_type=FileAsset.EntityTypeContext.ISSUE_ATTACHMENT,
            asset="",
            is_uploaded=True,
            external_source=DOCUMENT_ATTACHMENT_SOURCE,
            external_id=str(document.id),
        )
        _remark(acceptance, 1, people["anna"])
        key = DocumentVersion.objects.get(document=document, number=1).storage_key

        response = _delete(acceptance, people["owner"], 1)

        assert response.status_code == status.HTTP_200_OK, response.data
        assert response.data["status"] == "preparation"
        assert response.data["current_version"] is None
        assert response.data["document_id"] is None
        assert response.data["remote_file_remains"] is False
        # the bytes, the remarks, the document and its attachment row are gone for good
        assert storage.deleted == [key] and key not in storage.objects
        assert not DocumentAnnotation.all_objects.exists()
        assert not Document.objects.filter(pk=document.pk).exists()
        assert not FileAsset.objects.filter(pk=asset.pk).exists()
        purged = DocumentVersion.all_objects.get(document=document, number=1)
        assert purged.purged_at is not None and purged.storage_key == "" and purged.sha256 == ""
        # the version stays for everyone as a marker, with who removed the file and when
        versions = _client(people["bystander"]).get(_url(acceptance, "versions/")).data
        assert len(versions) == 1
        assert versions[0]["file_removed_at"] is not None
        assert versions[0]["file_removed_by"] == str(people["owner"].id)
        assert versions[0]["file_removal_reason"] == ""
        assert versions[0]["withdrawn_at"] is not None
        assert versions[0]["can_delete"] is False
        verbs = [event["verb"] for event in _history(acceptance, people["bystander"])]
        assert verbs[0] == "file_removed"

    def test_the_latest_of_two_versions_goes_and_the_acceptance_is_back_on_the_first(
        self, storage, acceptance, people
    ):
        _set_worked_example(acceptance, people)
        _add_version(acceptance, people, 1)
        _add_version(acceptance, people, 2)
        _keep_bytes(storage)

        response = _delete(acceptance, people["owner"], 2, reason="Wrong client")

        assert response.status_code == status.HTTP_200_OK, response.data
        assert response.data["current_version"] == 1
        assert response.data["status"] == "in_approval"
        document = Document.objects.get(issue=acceptance)
        assert Approval.objects.get(issue=acceptance).document_id == document.id
        assert DocumentVersion.objects.get(document=document, number=1).storage_key != ""
        assert DocumentVersion.all_objects.get(document=document, number=2).purged_at is not None
        versions = _client(people["owner"]).get(_url(acceptance, "versions/")).data
        assert [(v["number"], v["file_removal_reason"]) for v in versions] == [(1, ""), (2, "Wrong client")]
        # the numbers go on after the removed one
        assert _add_version(acceptance, people, 3)["number"] == 3

    def test_remarks_and_replies_do_not_block_it(self, storage, acceptance, people):
        _set_worked_example(acceptance, people)
        _add_version(acceptance, people, 1)
        _remark(acceptance, 1, people["anna"])

        assert _delete(acceptance, people["owner"], 1).status_code == status.HTTP_200_OK

    def test_who_added_the_version_a_project_admin_and_a_workspace_admin_may_but_nobody_else(
        self, storage, session_client, workspace_admin, acceptance, people
    ):
        _set_worked_example(acceptance, people)
        _add_version(acceptance, people, 1)
        for name in ("anna", "bystander"):
            refused = _delete(acceptance, people[name], 1)
            assert refused.status_code == status.HTTP_403_FORBIDDEN, name
            assert refused.data["error_code"] == "not_allowed"
        assert _read(acceptance, people["anna"])["latest_version"]["can_delete"] is False
        assert _read(acceptance, people["owner"])["latest_version"]["can_delete"] is True
        assert _delete(acceptance, workspace_admin, 1).status_code == status.HTTP_200_OK

        _add_version(acceptance, people, 2)
        assert session_client.post(_url(acceptance, "versions/2/delete/"), {}, format="json").status_code == 200

    def test_an_older_version_that_was_withdrawn_can_be_removed_too(self, storage, acceptance, people):
        _set_worked_example(acceptance, people)
        _add_version(acceptance, people, 1)
        _client(people["owner"]).post(_url(acceptance, "versions/1/withdraw/"), {}, format="json")
        _keep_bytes(storage)

        response = _delete(acceptance, people["owner"], 1)

        assert response.status_code == status.HTTP_200_OK, response.data
        assert len(storage.deleted) == 1

    def test_a_file_cannot_be_removed_twice_and_a_removed_version_cannot_be_sent_again(
        self, storage, acceptance, people
    ):
        _set_worked_example(acceptance, people)
        _add_version(acceptance, people, 1)
        _add_version(acceptance, people, 2)
        assert _delete(acceptance, people["owner"], 2).status_code == status.HTTP_200_OK

        again = _delete(acceptance, people["owner"], 2)
        assert again.status_code == status.HTTP_409_CONFLICT
        assert again.data["error_code"] == "file_removed"
        purged = DocumentVersion.all_objects.get(document__issue=acceptance, number=2)
        send = _client(people["owner"]).post(
            _url(acceptance, "versions/"), {"document_version_id": str(purged.id)}, format="json"
        )
        assert send.status_code == status.HTTP_409_CONFLICT
        assert send.data["error_code"] == "file_removed"

    def test_there_must_be_such_a_version_and_a_guest_who_takes_no_part_is_kept_out(self, acceptance, people):
        assert _delete(acceptance, people["owner"], 7).status_code == status.HTTP_404_NOT_FOUND
        _add_version(acceptance, people, 1)
        assert _delete(acceptance, people["guest"], 1).status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.contract
@pytest.mark.django_db
class TestRemovalAfterDecisions:
    def _decided(self, acceptance, people):
        _set_worked_example(acceptance, people)
        _add_version(acceptance, people, 1)
        _approve_ok(acceptance, people, _read(acceptance, people["owner"]), "Treść")

    def test_only_the_admins_may_and_they_must_give_a_reason(
        self, storage, session_client, workspace_admin, acceptance, people
    ):
        self._decided(acceptance, people)
        data = _read(acceptance, people["owner"])
        assert data["latest_version"]["can_delete"] is False

        refused = _delete(acceptance, people["owner"], 1, reason="Wrong client")
        assert refused.status_code == status.HTTP_403_FORBIDDEN
        assert refused.data["error_code"] == "not_allowed"
        data = session_client.get(_url(acceptance)).data
        assert data["latest_version"]["can_delete"] is True
        assert data["latest_version"]["delete_needs_reason"] is True

        for reason in (None, "   "):
            missing = session_client.post(
                _url(acceptance, "versions/1/delete/"), {} if reason is None else {"reason": reason}, format="json"
            )
            assert missing.status_code == status.HTTP_400_BAD_REQUEST
            assert missing.data["error_code"] == "reason_required"
        too_long = _delete(acceptance, workspace_admin, 1, reason="x" * 1001)
        assert too_long.data["error_code"] == "reason_too_long"
        assert DocumentVersion.objects.filter(document__issue=acceptance, purged_at__isnull=True).exists()

        response = _delete(acceptance, workspace_admin, 1, reason="Another client's artwork")

        assert response.status_code == status.HTTP_200_OK, response.data
        assert response.data["status"] == "preparation"

    def test_the_decisions_and_the_reason_stay_in_the_history_without_the_file(self, storage, acceptance, people):
        self._decided(acceptance, people)
        _keep_bytes(storage)
        admin = WorkspaceMember.objects.get(workspace=acceptance.workspace, role=20).member
        assert _delete(acceptance, admin, 1, reason="Another client's artwork").status_code == status.HTTP_200_OK

        detail = _client(people["owner"]).get(_url(acceptance, "versions/1/")).data

        assert detail["file_removal_reason"] == "Another client's artwork"
        assert detail["file_removed_by"] == str(admin.id)
        assert [decision["decided_by"] for decision in detail["decisions"]] == [str(people["anna"].id)]
        assert detail["decision_count"] == 1
        event = _history(acceptance, people["bystander"])[0]
        assert event["verb"] == "file_removed"
        assert event["payload"]["had_decisions"] is True
        assert event["payload"]["reason"] == "Another client's artwork"
        assert len(storage.deleted) == 1

    def test_the_file_of_an_older_decided_version_goes_without_moving_the_acceptance(
        self, storage, session_client, acceptance, people
    ):
        _set_worked_example(acceptance, people)
        _add_version(acceptance, people, 1)
        _approve_ok(acceptance, people, _read(acceptance, people["owner"]), "Treść")
        _add_version(acceptance, people, 2)
        before = _read(acceptance, people["owner"])

        response = session_client.post(_url(acceptance, "versions/1/delete/"), {"reason": "Wrong file"}, format="json")

        assert response.status_code == status.HTTP_200_OK, response.data
        assert response.data["current_version"] == 2
        assert response.data["status"] == before["status"]
        assert Document.objects.filter(issue=acceptance).exists()
        assert DocumentVersion.all_objects.get(document__issue=acceptance, number=1).purged_at is not None

    def test_a_request_for_corrections_counts_as_a_decision(self, storage, session_client, acceptance, people):
        _set_worked_example(acceptance, people)
        _add_version(acceptance, people, 1)
        _client(people["anna"]).post(_url(acceptance, "request-corrections/"), {"comment": "Fix"}, format="json")

        refused = _delete(acceptance, people["owner"], 1)
        assert refused.status_code == status.HTTP_403_FORBIDDEN

        response = session_client.post(_url(acceptance, "versions/1/delete/"), {"reason": "Wrong file"}, format="json")
        assert response.status_code == status.HTTP_200_OK, response.data
        assert response.data["status"] == "preparation"
