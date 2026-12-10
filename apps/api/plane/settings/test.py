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

# pytest-xdist runs the tests in several worker processes (PYTEST_XDIST_WORKER=gw0, gw1, ...). pytest-django already
# gives each worker its own database; the cache gets its own Redis database too, so the workers cannot clear or
# overwrite each other's keys. Database 0 stays with a plain single-process run, so workers use 1 to 15 (the Redis
# default is 16 databases).
_xdist_worker = os.environ.get("PYTEST_XDIST_WORKER", "")  # noqa
XDIST_REDIS_DB = int(_xdist_worker[2:]) + 1 if _xdist_worker.startswith("gw") else None
if XDIST_REDIS_DB is not None and REDIS_URL:  # noqa
    CACHES["default"]["LOCATION"] = f"{REDIS_URL.rstrip('/')}/{XDIST_REDIS_DB}"  # noqa
