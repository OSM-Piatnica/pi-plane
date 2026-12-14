# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# Modified by Okręgowa Spółdzielnia Mleczarska w Piątnicy in 2026.
# See the LICENSE file for details.

"""Test Settings"""

import os

from .common import *  # noqa

DEBUG = True

# Send it in a dummy outbox
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"

INSTALLED_APPS.append(  # noqa
    "plane.tests"
)

# The default PBKDF2 hasher is deliberately slow (about 1M iterations); the tests create and check passwords all
# the time and spent most of their set-up time in it. MD5 is fine for throwaway test users.
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

# pytest-xdist runs the tests in several worker processes (PYTEST_XDIST_WORKER=gw0, gw1, ...). pytest-django already
# gives each worker its own database; the Redis URL gets its own database number too, so the workers cannot clear
# or overwrite each other's keys (both the Django cache and redis_instance() read it). Database 0 stays with a plain
# single-process run, so workers use 1 to 15 (the Redis default is 16 databases).
_xdist_worker = os.environ.get("PYTEST_XDIST_WORKER", "")  # noqa
if _xdist_worker.startswith("gw") and REDIS_URL:  # noqa
    REDIS_URL = f"{REDIS_URL.rstrip('/')}/{int(_xdist_worker[2:]) + 1}"  # noqa
    CACHES["default"]["LOCATION"] = REDIS_URL  # noqa
