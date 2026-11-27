# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Bot tokens for MCP: every request runs as the person in X-Plane-Act-As, with that person's permissions, and
reaches only their own work items (the project lead: also the unassigned ones)."""

from uuid import uuid4

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from plane.db.models import (
    APIToken,
    BotTypeEnum,
    Issue,
    IssueAssignee,
    IssueComment,
    IssueGroupAssignee,
    Project,
    ProjectMember,
    State,
    User,
    UserGroup,
    UserGroupMember,
    Workspace,
    WorkspaceMember,
)
from plane.license.models import Instance, InstanceAdmin
from plane.utils.service_account import get_delegate_account

TOKENS = "/api/instances/service-tokens/"


@pytest.fixture
def instance(db):
    return Instance.objects.create(
        instance_name="Test",
        instance_id=uuid4().hex,
        current_version="1.0.0",
        last_checked_at=timezone.now(),
        is_setup_done=True,
    )


@pytest.fixture
def instance_admin(instance, create_user):
    return InstanceAdmin.objects.create(instance=instance, user=create_user, role=20)


def _person(email, workspace=None, role=15):
    user = User.objects.create(email=email, username=email.split("@")[0], first_name=email.split("@")[0])
    if workspace is not None:
        WorkspaceMember.objects.create(workspace=workspace, member=user, role=role)
    return user


def _project(workspace, name, identifier, members=(), network=2):
    project = Project.objects.create(name=name, identifier=identifier, workspace=workspace, network=network)
    for user, role in members:
        ProjectMember.objects.create(project=project, member=user, role=role)
    return project


def _act_as_token(session_client, workspace):
    response = session_client.post(
        TOKENS, {"workspace": str(workspace.id), "label": "MCP", "access": "act_as"}, format="json"
    )
    assert response.status_code == 201, response.data
    return response.data


def _client(token, email=None):
    client = APIClient()
    if email:
        client.credentials(HTTP_X_API_KEY=token, HTTP_X_PLANE_ACT_AS=email)
    else:
        client.credentials(HTTP_X_API_KEY=token)
    return client


def _items(workspace, project):
    return f"/api/v1/workspaces/{workspace.slug}/projects/{project.id}/work-items/"


@pytest.mark.contract
@pytest.mark.django_db
class TestActAsTokenAdmin:
    def test_creates_a_delegate_account_that_joins_nothing(self, session_client, instance_admin, workspace):
        _project(workspace, "Public", "PUB")
        data = _act_as_token(session_client, workspace)

        assert data["access"] == "act_as"
        assert data["project_count"] is None
        assert data["token"].startswith("plane_api_")
        account = get_delegate_account(workspace.id)
        assert account.is_bot and account.bot_type == BotTypeEnum.SERVICE_DELEGATE
        assert not WorkspaceMember.objects.filter(member=account).exists()
        assert not ProjectMember.objects.filter(member=account).exists()
        assert APIToken.objects.get(token=data["token"]).workspace_id == workspace.id

    def test_lists_both_kinds_and_rejects_an_unknown_access(self, session_client, instance_admin, workspace):
        read = session_client.post(TOKENS, {"workspace": str(workspace.id), "label": "Copilot"}, format="json")
        assert read.status_code == 201 and read.data["access"] == "read"
        act_as = _act_as_token(session_client, workspace)

        rows = {row["id"]: row["access"] for row in session_client.get(TOKENS).data}
        assert rows == {read.data["id"]: "read", act_as["id"]: "act_as"}

        wrong = session_client.post(
            TOKENS, {"workspace": str(workspace.id), "label": "X", "access": "admin"}, format="json"
        )
        assert wrong.status_code == 400
        assert wrong.data == {"error": "access must be read or act_as"}

    def test_only_instance_admins_create_them(self, session_client, instance, workspace):
        response = session_client.post(
            TOKENS, {"workspace": str(workspace.id), "label": "MCP", "access": "act_as"}, format="json"
        )
        assert response.status_code == 403
        assert not APIToken.objects.exists()

    def test_a_deactivated_delegate_account_is_not_brought_back(self, session_client, instance_admin, workspace):
        _act_as_token(session_client, workspace)
        account = get_delegate_account(workspace.id)
        account.is_active = False
        account.save(update_fields=["is_active"])
        response = session_client.post(
            TOKENS, {"workspace": str(workspace.id), "label": "MCP", "access": "act_as"}, format="json"
        )
        assert response.status_code == 409
        account.refresh_from_db()
        assert account.is_active is False
        assert APIToken.objects.filter(user=account).count() == 1

    def test_revoking_stops_the_token(self, session_client, instance_admin, workspace):
        anna = _person("anna@example.com", workspace)
        project = _project(workspace, "Public", "PUB", members=[(anna, 15)])
        data = _act_as_token(session_client, workspace)
        client = _client(data["token"], anna.email)
        assert client.get(_items(workspace, project)).status_code == 200

        assert session_client.delete(f"{TOKENS}{data['id']}/").status_code == 204
        assert client.get(_items(workspace, project)).status_code in (401, 403)


@pytest.mark.contract
@pytest.mark.django_db
class TestActAsTokenAccess:
    @pytest.fixture
    def setup(self, session_client, instance_admin, workspace):
        anna = _person("anna@example.com", workspace)
        bartek = _person("bartek@example.com", workspace)
        shared = _project(workspace, "Shared", "SHR", members=[(anna, 15), (bartek, 15)])
        hidden = _project(workspace, "Hidden", "HID", members=[(bartek, 15)], network=0)
        token = _act_as_token(session_client, workspace)["token"]
        return {"anna": anna, "bartek": bartek, "shared": shared, "hidden": hidden, "token": token}

    def test_needs_a_person(self, setup, workspace):
        response = _client(setup["token"]).get(_items(workspace, setup["shared"]))
        assert response.status_code == 403
        assert "X-Plane-Act-As" in str(response.data)

    @pytest.mark.parametrize("email", ["nobody@example.com", "outsider@example.com"])
    def test_the_person_must_be_an_active_member_of_the_workspace(self, setup, workspace, email):
        other = Workspace.objects.create(name="Other", slug="other", owner=setup["anna"])
        _person("outsider@example.com", other)
        response = _client(setup["token"], email).get(_items(workspace, setup["shared"]))
        assert response.status_code == 403
        assert "not an active member" in str(response.data)

    def test_cannot_act_as_a_bot(self, setup, workspace):
        bot = get_delegate_account(workspace.id)
        response = _client(setup["token"], bot.email).get(_items(workspace, setup["shared"]))
        assert response.status_code == 403

    def test_reads_with_the_permissions_of_the_person(self, setup, workspace):
        Issue.objects.create(name="Hidden work", project=setup["hidden"], workspace=workspace)
        anna = _client(setup["token"], "ANNA@example.com")  # the e-mail is matched without case
        assert anna.get(_items(workspace, setup["shared"])).status_code == 200
        # Anna is not a member of the private project, so Plane refuses her
        assert anna.get(_items(workspace, setup["hidden"])).status_code in (403, 404)
        bartek = _client(setup["token"], setup["bartek"].email)
        assert bartek.get(_items(workspace, setup["hidden"])).status_code == 200

    def test_creates_changes_comments_and_deletes_as_the_person(self, setup, workspace):
        # creating and deleting is for the project lead
        setup["shared"].project_lead = setup["anna"]
        setup["shared"].save()
        anna = _client(setup["token"], setup["anna"].email)
        base = _items(workspace, setup["shared"])

        created = anna.post(base, {"name": "Order labels"}, format="json")
        assert created.status_code == 201, created.data
        issue = Issue.objects.get(pk=created.data["id"])
        assert issue.created_by_id == setup["anna"].id

        done = State.objects.create(name="Done", group="completed", project=setup["shared"], workspace=workspace)
        changed = anna.patch(f"{base}{issue.id}/", {"state": str(done.id), "priority": "high"}, format="json")
        assert changed.status_code == 200, changed.data
        issue.refresh_from_db()
        assert issue.state_id == done.id and issue.priority == "high"
        assert issue.updated_by_id == setup["anna"].id

        comment = anna.post(f"{base}{issue.id}/comments/", {"comment_html": "<p>Done</p>"}, format="json")
        assert comment.status_code == 201, comment.data
        assert IssueComment.objects.get(pk=comment.data["id"]).actor_id == setup["anna"].id

        assert anna.delete(f"{base}{issue.id}/").status_code == 204
        assert not Issue.objects.filter(pk=issue.id).exists()

    def test_plane_still_decides_what_the_person_may_do(self, setup, workspace):
        # Bartek leads the project, but he did not create the work item and is not a project admin: Plane refuses
        setup["shared"].project_lead = setup["bartek"]
        setup["shared"].save()
        issue = Issue.objects.create(name="Anna's", project=setup["shared"], workspace=workspace)
        issue.created_by = setup["anna"]
        issue.save()
        bartek = _client(setup["token"], setup["bartek"].email)
        assert bartek.delete(f"{_items(workspace, setup['shared'])}{issue.id}/").status_code == 403
        # and Anna cannot write in a project she is not a member of
        anna = _client(setup["token"], setup["anna"].email)
        assert anna.post(_items(workspace, setup["hidden"]), {"name": "X"}, format="json").status_code in (403, 404)
        assert Issue.objects.filter(pk=issue.id).exists()
        assert not Issue.objects.filter(name="X").exists()

    def test_writes_nothing_but_work_items_and_comments(self, setup, workspace):
        anna = _client(setup["token"], setup["anna"].email)
        project_url = f"/api/v1/workspaces/{workspace.slug}/projects/{setup['shared'].id}/"
        for method, url, body in (
            ("patch", project_url, {"name": "Renamed"}),
            ("delete", project_url, None),
            ("post", f"{project_url}states/", {"name": "New", "color": "#000000"}),
            ("post", f"{project_url}labels/", {"name": "New"}),
            ("post", f"/api/v1/workspaces/{workspace.slug}/projects/", {"name": "New", "identifier": "NEW"}),
        ):
            response = getattr(anna, method)(url, body, format="json")
            assert response.status_code == 403, (method, url)
            assert "can only read projects and the person's own work items" in str(response.data)
        setup["shared"].refresh_from_db()
        assert setup["shared"].name == "Shared"

    def test_works_only_in_its_workspace(self, setup, workspace):
        other = Workspace.objects.create(name="Other", slug="other", owner=setup["anna"])
        WorkspaceMember.objects.create(workspace=other, member=setup["anna"], role=20)
        anna = _client(setup["token"], setup["anna"].email)
        assert anna.get(f"/api/v1/workspaces/{other.slug}/projects/").status_code == 403
        assert anna.get("/api/v1/users/me/").status_code == 403

    def test_read_tokens_stay_read_only(self, session_client, instance_admin, workspace):
        project = _project(workspace, "Public", "PUB")
        read = session_client.post(TOKENS, {"workspace": str(workspace.id), "label": "Copilot"}, format="json")
        # the act-as header does not turn a read token into a writing one
        client = _client(read.data["token"], "test@plane.so")
        assert client.post(_items(workspace, project), {"name": "X"}, format="json").status_code == 403
        assert not Issue.objects.filter(name="X").exists()


def _assign(issue, person):
    IssueAssignee.objects.create(issue=issue, assignee=person, project=issue.project, workspace=issue.workspace)


@pytest.mark.contract
@pytest.mark.django_db
class TestActAsTokenScope:
    """A person reaches only their own work items; the project lead also the unassigned ones."""

    @pytest.fixture
    def setup(self, session_client, instance_admin, workspace):
        anna = _person("anna@example.com", workspace)
        bartek = _person("bartek@example.com", workspace)
        lena = _person("lena@example.com", workspace)
        project = _project(workspace, "Shared", "SHR", members=[(anna, 15), (bartek, 15), (lena, 20)])
        project.project_lead = lena
        project.save()

        def item(name, *people):
            issue = Issue.objects.create(name=name, project=project, workspace=workspace)
            for person in people:
                _assign(issue, person)
            return issue

        sales = UserGroup.objects.create(workspace=workspace, name="Sales")
        UserGroupMember.objects.create(workspace=workspace, group=sales, user=anna)
        through_group = item("Sales work")
        IssueGroupAssignee.objects.create(issue=through_group, group=sales, project=project, workspace=workspace)
        token = _act_as_token(session_client, workspace)["token"]
        return {
            "anna": _client(token, anna.email),
            "lena": _client(token, lena.email),
            "people": {"anna": anna, "bartek": bartek, "lena": lena},
            "project": project,
            "annas": item("Anna's", anna),
            "barteks": item("Bartek's", bartek),
            "lenas": item("Lena's", lena),
            "free": item("Nobody's"),
            "group": through_group,
            "base": _items(workspace, project),
        }

    @staticmethod
    def _names(response):
        assert response.status_code == 200, response.data
        return {row["name"] for row in response.data["results"]}

    def test_a_person_lists_only_their_own_work_items(self, setup):
        response = setup["anna"].get(setup["base"])
        assert self._names(response) == {"Anna's", "Sales work"}
        assert response.data["total_count"] == 2

    def test_the_lead_lists_their_own_and_the_unassigned_ones(self, setup):
        assert self._names(setup["lena"].get(setup["base"])) == {"Lena's", "Nobody's"}

    def test_other_peoples_work_items_do_not_exist(self, setup):
        anna, base = setup["anna"], setup["base"]
        for issue in (setup["barteks"], setup["free"]):
            assert anna.get(f"{base}{issue.id}/").status_code == 404
            assert anna.get(f"{base}{issue.id}/comments/").status_code == 404
            assert anna.patch(f"{base}{issue.id}/", {"priority": "high"}, format="json").status_code == 404
            comment = anna.post(f"{base}{issue.id}/comments/", {"comment_html": "<p>x</p>"}, format="json")
            assert comment.status_code == 404
        lena = setup["lena"]
        assert lena.get(f"{base}{setup['barteks'].id}/").status_code == 404
        assert lena.delete(f"{base}{setup['barteks'].id}/").status_code == 404
        assert Issue.objects.filter(pk=setup["barteks"].id).exists()
        assert not IssueComment.objects.exists()

    def test_an_external_id_does_not_reveal_another_persons_work_item(self, setup):
        setup["barteks"].external_id, setup["barteks"].external_source = "42", "jira"
        setup["barteks"].save()
        response = setup["anna"].get(setup["base"], {"external_id": "42", "external_source": "jira"})
        assert response.status_code == 404

    def test_a_person_changes_state_priority_description_and_dates(self, setup, workspace):
        done = State.objects.create(name="Done", group="completed", project=setup["project"], workspace=workspace)
        for issue in (setup["annas"], setup["group"]):
            response = setup["anna"].patch(
                f"{setup['base']}{issue.id}/",
                {
                    "state": str(done.id),
                    "priority": "urgent",
                    "description_html": "<p>Ready</p>",
                    "start_date": "2026-12-01",
                    "target_date": "2026-12-31",
                },
                format="json",
            )
            assert response.status_code == 200, response.data
            issue.refresh_from_db()
            assert issue.state_id == done.id and issue.priority == "urgent"
            assert str(issue.target_date) == "2026-12-31"
            assert issue.updated_by_id == setup["people"]["anna"].id
        comment = setup["anna"].post(
            f"{setup['base']}{setup['annas'].id}/comments/", {"comment_html": "<p>Done</p>"}, format="json"
        )
        assert comment.status_code == 201, comment.data

    @pytest.mark.parametrize(
        "body",
        [{"name": "Renamed"}, {"assignees": []}, {"group_assignee_ids": []}, {"labels": []}, {"parent": None}],
    )
    def test_a_person_cannot_rename_reassign_or_change_other_fields(self, setup, body):
        response = setup["anna"].patch(f"{setup['base']}{setup['annas'].id}/", body, format="json")
        assert response.status_code == 403
        assert "you can change only" in str(response.data)
        setup["annas"].refresh_from_db()
        assert setup["annas"].name == "Anna's"
        assert IssueAssignee.objects.filter(issue=setup["annas"]).count() == 1

    def test_a_person_cannot_create_or_delete(self, setup):
        assert setup["anna"].post(setup["base"], {"name": "New"}, format="json").status_code == 403
        assert setup["anna"].delete(f"{setup['base']}{setup['annas'].id}/").status_code == 403
        assert not Issue.objects.filter(name="New").exists()
        assert Issue.objects.filter(pk=setup["annas"].id).exists()

    def test_the_lead_renames_and_reassigns_the_unassigned_ones(self, setup):
        bartek = setup["people"]["bartek"]
        response = setup["lena"].patch(
            f"{setup['base']}{setup['free'].id}/",
            {"name": "Picked up", "assignees": [str(bartek.id)], "priority": "high"},
            format="json",
        )
        assert response.status_code == 200, response.data
        setup["free"].refresh_from_db()
        assert setup["free"].name == "Picked up"
        assignees = set(IssueAssignee.objects.filter(issue=setup["free"]).values_list("assignee_id", flat=True))
        assert assignees == {bartek.id}
        # assigned to Bartek now, so it is out of Lena's reach
        assert setup["lena"].get(f"{setup['base']}{setup['free'].id}/").status_code == 404

    def test_the_lead_creates_and_deletes(self, setup):
        created = setup["lena"].post(
            setup["base"],
            {"name": "New", "priority": "low", "assignees": [str(setup["people"]["anna"].id)]},
            format="json",
        )
        assert created.status_code == 201, created.data
        assert setup["lena"].post(setup["base"], {"name": "X", "labels": []}, format="json").status_code == 403
        # Lena is a project admin, so Plane lets her delete what she can reach
        assert setup["lena"].delete(f"{setup['base']}{setup['free'].id}/").status_code == 204
        assert not Issue.objects.filter(pk=setup["free"].id).exists()

    def test_reads_nothing_else_about_work_items(self, setup, workspace):
        own = f"{setup['base']}{setup['annas'].id}/"
        anna = setup["anna"]
        for url in (
            f"{own}links/",
            f"{own}activities/",
            f"{own}attachments/",
            f"{own}relations/",
            f"/api/v1/workspaces/{workspace.slug}/work-items/search/?search=Bartek",
            f"/api/v1/workspaces/{workspace.slug}/work-items/SHR-1/",
            f"/api/v1/workspaces/{workspace.slug}/projects/{setup['project'].id}/summary/",
        ):
            assert anna.get(url).status_code == 403, url
        assert anna.get(own, {"expand": "parent"}).status_code == 403
        assert anna.get(own, {"expand": "assignees,state"}).status_code == 200

    def test_reads_what_is_needed_around_the_work_items(self, setup, workspace):
        project = f"/api/v1/workspaces/{workspace.slug}/projects/{setup['project'].id}/"
        anna = setup["anna"]
        for url in (
            f"/api/v1/workspaces/{workspace.slug}/projects/",
            project,
            f"{project}states/",
            f"{project}labels/",
            f"{project}members/",
            f"/api/v1/workspaces/{workspace.slug}/members/",
        ):
            assert anna.get(url).status_code == 200, url
