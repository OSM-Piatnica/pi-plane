# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""A client that has spent its own one-time-code budget must not use up the shared one."""

from unittest import mock

import pytest

from plane.authentication.adapter.credential import CredentialAdapter
from plane.authentication.adapter.error import AuthenticationException
from plane.authentication.provider.credentials.one_time_code import OneTimeCodeProvider
from plane.settings.redis import redis_instance

EMAIL = "owner-admission@plane.so"


@pytest.fixture(autouse=True)
def _clean_redis():
    ri = redis_instance()
    for key in ri.scan_iter(f"one_time_code_{EMAIL}*"):
        ri.delete(key)
    yield
    for key in ri.scan_iter(f"one_time_code_{EMAIL}*"):
        ri.delete(key)


def provider(ip, code=None):
    instance = object.__new__(OneTimeCodeProvider)
    instance.key = EMAIL if code is None else f"one_time_code_{EMAIL}"
    instance.code = code
    instance._client_ip = lambda: ip
    return instance


@pytest.mark.unit
@pytest.mark.django_db
class TestOneTimeCodeAdmission:
    def test_exhausted_ip_does_not_consume_the_email_wide_issue_budget(self):
        attacker = provider("10.0.0.1")
        for _ in range(OneTimeCodeProvider.MAX_CODES_PER_WINDOW):
            attacker.initiate()
        for _ in range(OneTimeCodeProvider.MAX_CODES_PER_WINDOW_TOTAL * 2):
            with pytest.raises(AuthenticationException):
                attacker.initiate()

        provider("10.0.0.2").initiate()  # the owner, from another address, is still admitted

    def test_email_wide_issue_budget_blocks_many_admitted_clients(self):
        for i in range(OneTimeCodeProvider.MAX_CODES_PER_WINDOW_TOTAL):
            provider(f"10.0.1.{i}").initiate()
        with pytest.raises(AuthenticationException):
            provider("10.0.2.1").initiate()

    def test_exhausted_ip_does_not_consume_the_email_wide_verify_budget(self):
        key, token = provider("10.0.0.2").initiate()
        attacker = provider("10.0.0.1", code="00000000")
        for _ in range(OneTimeCodeProvider.MAX_VERIFY_ATTEMPTS_TOTAL * 2):
            with pytest.raises(AuthenticationException):
                attacker.set_user_data()

        owner = provider("10.0.0.2", code=token)
        with mock.patch.object(CredentialAdapter, "set_user_data") as accepted:
            owner.set_user_data()
        assert accepted.called
