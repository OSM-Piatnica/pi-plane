# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Connect Microsoft To Do from the profile settings: the redirect to Microsoft, the way back, status and disconnect."""

from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import pytest
from django.conf import settings as django_settings
from django.test import Client

from plane.authentication.provider.oidc.client import OidcProtocolError
from plane.db.models import MicrosoftTodoConnection, User
from plane.license.utils.encryption import decrypt_data
from plane.utils.microsoft_todo.connection import TodoSettings, store_connection

TENANT = "7f3c2a10-5b6e-4c1d-9a8f-2e4b6c8d0a12"
SETTINGS = TodoSettings(
    enabled=True, tenant_id=TENANT, client_id="11111111-2222-3333-4444-555555555555", client_secret="secret"
)
VIEWS = "plane.authentication.views.microsoft_todo"


@pytest.fixture
def person(db):
    return User.objects.create(email="jan.kowalski@piatnica.test", username="jan", first_name="Jan")


@pytest.fixture
def browser(person):
    client = Client()
    client.force_login(person)
    return client


@pytest.fixture
def enabled():
    with patch(f"{VIEWS}.get_todo_settings", return_value=SETTINGS):
        yield


def _connect(browser):
    """Starts connecting; the query Microsoft was sent."""
    response = browser.get("/auth/microsoft-todo/")
    assert response.status_code == 302
    location = urlsplit(response["Location"])
    return location, {k: v[0] for k, v in parse_qs(location.query).items()}


def _result(response):
    location = urlsplit(response["Location"])
    assert location.path == "/settings/profile/connections"
    return parse_qs(location.query)["microsoft_todo"][0]


@pytest.mark.contract
@pytest.mark.django_db
class TestConnect:
    def test_the_person_is_sent_to_microsoft_with_pkce_and_the_todo_scopes(self, browser, enabled):
        location, query = _connect(browser)

        assert f"{location.scheme}://{location.netloc}{location.path}" == (
            f"https://login.microsoftonline.com/{TENANT}/oauth2/v2.0/authorize"
        )
        assert query["client_id"] == SETTINGS.client_id
        assert query["redirect_uri"] == "http://testserver/auth/microsoft-todo/callback/"
        assert set(query["scope"].split()) == {
            "offline_access",
            "https://graph.microsoft.com/User.Read",
            "https://graph.microsoft.com/Tasks.ReadWrite",
        }
        assert query["code_challenge_method"] == "S256" and query["code_challenge"]
        assert query["login_hint"] == "jan.kowalski@piatnica.test"

    def test_switched_off_it_goes_back_to_the_settings(self, browser):
        with patch(f"{VIEWS}.get_todo_settings", return_value=TodoSettings(enabled=False)):
            response = browser.get("/auth/microsoft-todo/")
        assert _result(response) == "unavailable"

    def test_someone_not_signed_in_is_not_sent_to_microsoft(self, db, enabled):
        response = Client().get("/auth/microsoft-todo/")
        assert "login.microsoftonline.com" not in response["Location"]


@pytest.mark.contract
@pytest.mark.django_db
class TestCallback:
    def test_coming_back_connects_the_person_and_starts_a_sync(self, browser, person, enabled):
        _, query = _connect(browser)
        with (
            patch(f"{VIEWS}.client.post_form", return_value={"access_token": "a", "refresh_token": "r"}) as token,
            patch(
                f"{VIEWS}.client.get_json_with_bearer",
                return_value={"id": "the-oid", "mail": "Jan.Kowalski@piatnica.test"},
            ),
            patch("plane.bgtasks.microsoft_todo_task.sync_microsoft_todo.delay") as sync,
        ):
            response = browser.get("/auth/microsoft-todo/callback/", {"code": "c", "state": query["state"]})

        assert _result(response) == "connected"
        sent = token.call_args.args[1]
        assert sent["code_verifier"] and sent["redirect_uri"] == query["redirect_uri"]
        connection = MicrosoftTodoConnection.objects.get(user=person)
        assert connection.object_id == "the-oid" and connection.account_email == "Jan.Kowalski@piatnica.test"
        assert decrypt_data(connection.refresh_token) == "r"
        sync.assert_called_once_with(str(connection.id))

    def test_a_wrong_state_connects_nobody(self, browser, person, enabled):
        _connect(browser)
        with patch(f"{VIEWS}.client.post_form") as token:
            response = browser.get("/auth/microsoft-todo/callback/", {"code": "c", "state": "forged"})
        assert _result(response) == "failed"
        token.assert_not_called()
        assert not MicrosoftTodoConnection.objects.filter(user=person).exists()

    def test_a_state_works_once(self, browser, enabled):
        _, query = _connect(browser)
        with patch(f"{VIEWS}.client.post_form", side_effect=OidcProtocolError("x")):
            browser.get("/auth/microsoft-todo/callback/", {"code": "c", "state": query["state"]})
        with patch(f"{VIEWS}.client.post_form") as token:
            response = browser.get("/auth/microsoft-todo/callback/", {"code": "c", "state": query["state"]})
        assert _result(response) == "failed"
        token.assert_not_called()

    def test_cancelled_at_microsoft(self, browser, enabled):
        _, query = _connect(browser)
        response = browser.get("/auth/microsoft-todo/callback/", {"error": "access_denied", "state": query["state"]})
        assert _result(response) == "denied"

    def test_microsoft_refusing_the_code(self, browser, person, enabled):
        _, query = _connect(browser)
        with patch(f"{VIEWS}.client.post_form", side_effect=OidcProtocolError("invalid_grant")):
            response = browser.get("/auth/microsoft-todo/callback/", {"code": "c", "state": query["state"]})
        assert _result(response) == "failed"
        assert not MicrosoftTodoConnection.objects.filter(user=person).exists()

    def test_no_refresh_token_connects_nobody(self, browser, person, enabled):
        _, query = _connect(browser)
        with (
            patch(f"{VIEWS}.client.post_form", return_value={"access_token": "a"}),
            patch(f"{VIEWS}.client.get_json_with_bearer", return_value={"id": "oid"}),
        ):
            response = browser.get("/auth/microsoft-todo/callback/", {"code": "c", "state": query["state"]})
        assert _result(response) == "failed"
        assert not MicrosoftTodoConnection.objects.filter(user=person).exists()

    def test_another_person_cannot_finish_someone_elses_connecting(self, browser, enabled):
        _, query = _connect(browser)
        other = Client()
        other.force_login(User.objects.create(email="anna.nowak@piatnica.test", username="anna"))
        with patch(f"{VIEWS}.client.post_form") as token:
            other.get("/auth/microsoft-todo/callback/", {"code": "c", "state": query["state"]})
        token.assert_not_called()


@pytest.mark.contract
@pytest.mark.django_db
class TestBackToTheSamePage:
    """The person comes back to the page they clicked "Connect" on, e.g. a project with the settings window open."""

    PAGE = "/osm/projects/f2af3ef9-8b87-4894-8ead-b618ba68fd8e/issues/"

    def _connect_from(self, browser, next_path):
        response = browser.get("/auth/microsoft-todo/", {"next_path": next_path})
        return {k: v[0] for k, v in parse_qs(urlsplit(response["Location"]).query).items()}

    def _finish(self, browser, query):
        with (
            patch(f"{VIEWS}.client.post_form", return_value={"access_token": "a", "refresh_token": "r"}),
            patch(f"{VIEWS}.client.get_json_with_bearer", return_value={"id": "oid", "mail": "jan@piatnica.test"}),
            patch("plane.bgtasks.microsoft_todo_task.sync_microsoft_todo.delay"),
        ):
            return browser.get("/auth/microsoft-todo/callback/", {"code": "c", "state": query["state"]})

    def test_back_to_the_page_with_the_result(self, browser, enabled):
        response = self._finish(browser, self._connect_from(browser, self.PAGE))
        location = urlsplit(response["Location"])
        assert location.path == self.PAGE
        assert parse_qs(location.query) == {"microsoft_todo": ["connected"]}

    def test_the_page_keeps_its_own_query(self, browser, enabled):
        query = self._connect_from(browser, f"{self.PAGE}?layout=list&microsoft_todo=failed")
        response = browser.get("/auth/microsoft-todo/callback/", {"error": "access_denied", "state": query["state"]})
        location = urlsplit(response["Location"])
        assert location.path == self.PAGE
        assert parse_qs(location.query) == {"layout": ["list"], "microsoft_todo": ["denied"]}

    @pytest.mark.parametrize(
        "unsafe",
        ["https://evil.example/", "//evil.example/", "/\evil.example/", "/osm/../../etc", "javascript:alert(1)"],
    )
    def test_an_unsafe_page_is_never_followed(self, browser, enabled, unsafe):
        response = self._finish(browser, self._connect_from(browser, unsafe))
        location = urlsplit(response["Location"])
        app = urlsplit(django_settings.APP_BASE_URL or django_settings.WEB_URL)
        # Always Pi-Plane's own address; at most a harmless path on it, never another site
        assert (location.scheme, location.netloc) == (app.scheme, app.netloc)
        assert not location.path.startswith("//") and ".." not in location.path

    def test_switched_off_also_goes_back_to_the_page(self, browser):
        with patch(f"{VIEWS}.get_todo_settings", return_value=TodoSettings(enabled=False)):
            response = browser.get("/auth/microsoft-todo/", {"next_path": self.PAGE})
        location = urlsplit(response["Location"])
        assert location.path == self.PAGE and parse_qs(location.query) == {"microsoft_todo": ["unavailable"]}


@pytest.mark.contract
@pytest.mark.django_db
class TestConnectionStatus:
    def test_not_connected(self, session_client):
        with patch("plane.app.views.user.microsoft_todo.get_todo_settings", return_value=SETTINGS):
            response = session_client.get("/api/users/me/microsoft-todo/")
        assert response.status_code == 200
        assert response.data["available"] is True and response.data["connected"] is False

    def test_connected_and_then_disconnected(self, session_client, create_user):
        store_connection(create_user, refresh_token="r", object_id="oid", account_email="test@plane.so")

        response = session_client.get("/api/users/me/microsoft-todo/")
        assert response.data["connected"] is True
        assert response.data["status"] == "active" and response.data["account_email"] == "test@plane.so"
        assert "refresh_token" not in response.data

        assert session_client.delete("/api/users/me/microsoft-todo/").status_code == 204
        assert not MicrosoftTodoConnection.all_objects.filter(user=create_user).exists()

    def test_only_for_signed_in_people(self, api_client, db):
        assert api_client.get("/api/users/me/microsoft-todo/").status_code in (401, 403)
