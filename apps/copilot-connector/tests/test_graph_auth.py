# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from unittest import mock

import graph_auth


def test_one_msal_app_serves_every_call(monkeypatch):
    """Tokeny z pamieci MSAL: bez tego kazde zapytanie do Graph to osobne logowanie do Entra ID."""
    monkeypatch.setattr(graph_auth, "_app", None)
    app = mock.MagicMock()
    app.acquire_token_for_client.return_value = {"access_token": "t"}
    with mock.patch.object(graph_auth.msal, "ConfidentialClientApplication", return_value=app) as create:
        assert [graph_auth.get_access_token() for _ in range(3)] == ["t", "t", "t"]
    assert create.call_count == 1
