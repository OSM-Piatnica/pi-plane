# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Streamable HTTP: the transport is chosen by MCP_TRANSPORT or --http, the API key may come in 'x-api-key' as well
as 'Authorization: Bearer', a wrong or missing key gets 401, MCP_DEV_ACT_AS behind a tunnel needs the API key,
and every tool call is logged without its arguments."""

import logging
from unittest import mock

import pytest

pytest.importorskip("mcp")
import plane_mcp_server as srv  # noqa: E402
from mcp.server.auth.settings import AuthSettings  # noqa: E402
from starlette.testclient import TestClient  # noqa: E402

KEY = "k" * 40
INITIALIZE = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
              "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                         "clientInfo": {"name": "test", "version": "1"}}}
LIST_TOOLS = {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}
HEADERS = {"accept": "application/json, text/event-stream", "content-type": "application/json"}


@pytest.fixture
def client():
    auth = AuthSettings(issuer_url="http://localhost:3000", resource_server_url=None, validate_token_resource=False)
    app = srv.build_server(srv.StaticKeyVerifier(KEY), auth).streamable_http_app(
        stateless_http=True, json_response=True)
    with mock.patch.object(srv, "AUTH_MODE", "apikey"), TestClient(srv.ApiKeyHeaderMiddleware(app),
                                                                  base_url="http://127.0.0.1:3000") as c:
        yield c


def _post(client, body, **headers):
    return client.post("/mcp", json=body, headers={**HEADERS, **headers})


def test_x_api_key_lets_the_client_in(client):
    response = _post(client, INITIALIZE, **{"x-api-key": KEY})
    assert response.status_code == 200
    assert response.json()["result"]["serverInfo"]["name"] == "plane"
    tools = _post(client, LIST_TOOLS, **{"x-api-key": KEY}).json()["result"]["tools"]
    assert "list_projects" in {t["name"] for t in tools}


def test_bearer_still_works(client):
    assert _post(client, INITIALIZE, authorization="Bearer " + KEY).status_code == 200


@pytest.mark.parametrize("headers", [{}, {"x-api-key": "wrong"}, {"x-api-key": ""}, {"authorization": "Bearer zly"},
                                     # a wrong Authorization is not rescued by a good x-api-key
                                     {"authorization": "Bearer zly", "x-api-key": KEY}])
def test_missing_or_wrong_key_is_401_and_runs_no_tool(client, headers):
    with mock.patch.object(srv, "_visible_projects") as projects:
        call = {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "list_projects", "arguments": {}}}
        assert _post(client, INITIALIZE, **headers).status_code == 401
        assert _post(client, call, **headers).status_code == 401
    projects.assert_not_called()


def test_transport_from_env_and_flag():
    with mock.patch.dict("os.environ", {"MCP_TRANSPORT": ""}):
        assert srv._parse_args([]).transport == "stdio"
        assert srv._parse_args(["--http"]).transport == "http"
        assert srv._parse_args(["--transport", "http"]).transport == "http"
    with mock.patch.dict("os.environ", {"MCP_TRANSPORT": "http"}):
        assert srv._parse_args([]).transport == "http"
        assert srv._parse_args(["--transport", "stdio"]).transport == "stdio"
    with mock.patch.dict("os.environ", {"MCP_TRANSPORT": "sse"}), pytest.raises(SystemExit):
        srv._parse_args([])


@pytest.mark.parametrize("auth, act_as, is_local, public_url, refused", [
    ("apikey", "me@x.test", True, True, False),     # Copilot Studio through a tunnel, as one person
    ("apikey", "me@x.test", False, False, True),    # never listening beyond localhost
    ("none", "me@x.test", True, True, True),        # through a tunnel only with the API key
    ("none", "me@x.test", True, False, False),      # MCP Inspector on this computer
    ("none", "", True, True, True),                 # anonymous behind a tunnel
    ("apikey", "", False, True, False),
])
def test_startup_rules(auth, act_as, is_local, public_url, refused):
    with mock.patch.object(srv, "AUTH_MODE", auth), mock.patch.object(srv, "DEV_ACT_AS", act_as), \
            mock.patch.dict("os.environ", {"MCP_ALLOW_ANONYMOUS": ""}):
        assert bool(srv._startup_problem(is_local, public_url)) is refused


def test_tool_calls_are_logged_without_arguments(caplog):
    def tool(query: str) -> str:
        raise srv.PlaneError("Tajny tytul zadania")

    wrapped = srv._with_language(lambda query: "ok")
    failing = srv._with_language(tool)
    with mock.patch.object(srv, "_LOG_TOOL_CALLS", True), caplog.at_level(logging.INFO, logger="plane-mcp"):
        wrapped(query="Tajny tytul zadania")
        with pytest.raises(srv.PlaneError):
            failing(query="Tajny tytul zadania")
    lines = [r.getMessage() for r in caplog.records]
    assert any(": ok (" in line for line in lines)
    assert any("tool: blad (PlaneError)" in line for line in lines)
    assert not any("Tajny" in line for line in lines)


def test_tool_calls_are_not_logged_in_stdio(caplog):
    with caplog.at_level(logging.INFO, logger="plane-mcp"):
        srv._with_language(lambda: "ok")()
    assert not [r for r in caplog.records if "narzedzie" in r.getMessage()]


def _plane_check(caplog, get, **env):
    with mock.patch.object(srv, "_get", get), mock.patch.dict("os.environ", env), \
            caplog.at_level(logging.INFO, logger="plane-mcp"):
        srv._check_plane()
    return [r.getMessage() for r in caplog.records]


def test_startup_says_plane_works(caplog):
    lines = _plane_check(caplog, lambda *a, **k: [], PLANE_BASE_URL="https://plane.example.com")
    assert any("polaczenie i bot token dzialaja" in line for line in lines)


def test_startup_names_the_problem_with_plane_without_stopping(caplog):
    def refuse(*a, **k):
        raise srv.PlaneError("Plane: HTTP 403 - token API Plane nie ma dostepu do tego zasobu")
    lines = _plane_check(caplog, refuse, PLANE_BASE_URL="https://plane.example.com")
    assert any("HTTP 403" in line and "PLANE_WORKSPACE_SLUG" in line for line in lines)


def test_startup_warns_about_a_workspace_in_the_address(caplog):
    lines = _plane_check(caplog, lambda *a, **k: [], PLANE_BASE_URL="https://plane.example.com/my-workspace/",
                         PLANE_API_URL="https://plane.example.com")
    assert any("PLANE_BASE_URL zawiera sciezke (/my-workspace/)" in line for line in lines)
    assert not any("PLANE_API_URL zawiera" in line for line in lines)


def test_a_web_page_instead_of_the_api_says_which_setting_to_check():
    page = mock.Mock(status_code=200, headers={"content-type": "text/html; charset=utf-8"})
    with (mock.patch.object(srv._session, "get", return_value=page),
          mock.patch.object(srv, "_reader_email", lambda: None),
          pytest.raises(srv.PlaneError, match="strona HTML.*bez sciezki.*PLANE_WORKSPACE_SLUG")):
        srv._get("/projects/")


TENANT = "00000000-0000-0000-0000-00000000000a"
APP = "00000000-0000-0000-0000-00000000000b"


@pytest.fixture
def entra():
    """EntraVerifier z wlasnym kluczem zamiast kluczy Entra; zwraca (verifier, token(**zmiany))."""
    import time

    import jwt
    from cryptography.hazmat.primitives.asymmetric import rsa

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    verifier = srv.EntraVerifier(TENANT, ["api://" + APP, APP])
    verifier._jwks = mock.Mock(get_signing_key_from_jwt=lambda token: mock.Mock(key=key.public_key()))

    def token(**changes):
        now = int(time.time())
        claims = {"iss": "https://login.microsoftonline.com/" + TENANT + "/v2.0", "tid": TENANT, "aud": APP,
                  "oid": "o-1", "scp": "access_as_user", "iat": now, "nbf": now, "exp": now + 3600, **changes}
        return jwt.encode(claims, key, algorithm="RS256")
    return verifier, token


def test_a_valid_entra_token_is_accepted(entra):
    verifier, token = entra
    assert verifier._verify(token()).subject == "o-1"


def test_a_token_from_a_server_clock_slightly_behind_is_accepted(entra):
    import time
    verifier, token = entra
    ahead = int(time.time()) + 60   # Entra's clock a minute ahead of this server
    assert verifier._verify(token(iat=ahead, nbf=ahead)) is not None


def test_an_expired_token_is_refused_so_the_client_renews_it(entra, client):
    import time
    verifier, token = entra
    assert verifier._verify(token(exp=int(time.time()) - 600)) is None
    # the client gets 401 with WWW-Authenticate - the signal for Copilot to use its refresh token
    response = _post(client, INITIALIZE, authorization="Bearer expired")
    assert response.status_code == 401
    assert "invalid_token" in response.headers["www-authenticate"]
