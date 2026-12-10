# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""
A Microsoft Graph client for one person's Microsoft To Do, acting as that person.

Microsoft does not let an application write To Do tasks on its own (the application permission is not supported for
creating tasks), so Pi-Plane uses the delegated permission ``Tasks.ReadWrite``: the refresh token Entra hands out when
the person signs in to Pi-Plane with Microsoft is exchanged for an access token whenever Pi-Plane syncs. Entra may
answer with a new refresh token; ``refresh_token`` is then the one to keep.

Nothing here writes a token or the client secret to a log or into an error.
"""

import json as json_module
import logging
import time
from dataclasses import dataclass
from datetime import datetime, time as day_time, timedelta
from urllib.parse import quote, urlsplit

import httpx

logger = logging.getLogger("plane.external")

LOGIN_ROOT = "https://login.microsoftonline.com"
GRAPH_ROOT = "https://graph.microsoft.com/v1.0"
GRAPH_HOST = "graph.microsoft.com"
# What the refresh token is exchanged for; offline_access keeps a refresh token coming
TODO_SCOPE = "https://graph.microsoft.com/Tasks.ReadWrite offline_access"

TIMEOUT = httpx.Timeout(30.0, connect=10.0)
MAX_RESPONSE_BYTES = 8 * 1024 * 1024
THROTTLED_STATUSES = (429, 503)
MAX_ATTEMPTS = 3
MAX_WAIT = 30.0
MAX_PAGES = 50
NOON = day_time(12, 0)


@dataclass(frozen=True)
class TaskState:
    """What Pi-Plane reads of a task in To Do: the tick and the due date it takes over, and for a task the person added
    there themselves, its title and importance."""

    completed: bool
    # The due day, or None when the task has none
    due: object = None
    # False when the due date came in a shape this code does not read: then it is left alone
    due_readable: bool = True
    title: str = ""
    # "low", "normal" or "high" (the star)
    importance: str = "normal"


def due_day(value):
    """The day of a Graph ``dueDateTime``; ``(readable, day)``.

    To Do keeps a due date as the start of that day in the person's time zone, given in UTC (``2026-12-24T23:00``
    is 25 December in Poland). Twelve hours later is always the right day, wherever the person works between UTC-11
    and UTC+12. Noon UTC is what Pi-Plane sends: that day.
    """
    if not value:
        return True, None
    try:
        if str(value.get("timeZone") or "UTC").upper() not in ("UTC", "ETC/UTC"):
            return False, None
        moment = datetime.fromisoformat(str(value["dateTime"])[:19])
    except (AttributeError, KeyError, TypeError, ValueError):
        return False, None
    if moment.time() == NOON:
        return True, moment.date()
    return True, (moment + timedelta(hours=12)).date()


class TodoError(Exception):
    """A failure talking to Microsoft. ``str()`` is a fixed text, safe to store and log."""


class TodoAuthError(TodoError):
    """Microsoft no longer accepts the person's refresh token: they have to sign in to Pi-Plane with Microsoft again."""


class TodoNotFoundError(TodoError):
    """The list or task is gone (the person deleted it in To Do)."""


class TodoThrottledError(TodoError):
    """Microsoft is limiting requests; try on the next run."""


def _retry_after(headers):
    try:
        return max(0.0, float(headers.get("Retry-After") or ""))
    except ValueError:
        return None


class TodoClient:
    """
    One person's To Do. ``refresh_token`` is replaced when Microsoft hands out a new one; the caller stores it.
    ``transport`` and ``sleep`` are there for the tests, which run without a network.
    """

    def __init__(self, *, tenant_id, client_id, client_secret, refresh_token, transport=None, sleep=time.sleep):
        self._tenant_id = tenant_id
        self._client_id = client_id
        self._client_secret = client_secret
        self.refresh_token = refresh_token
        self._access_token = None
        self._sleep = sleep
        # Never follow a redirect (the token would travel with it) and never pick up proxy settings of the process
        self._http = httpx.Client(transport=transport, timeout=TIMEOUT, follow_redirects=False, trust_env=False)

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        self.close()

    def close(self):
        self._http.close()

    # ------------------------------------------------------------------ transport

    def _send(self, method, url, *, what, **kwargs):
        """One exchange; retried a few times on 429/503. Returns the status and the parsed JSON body (or None)."""
        waited = 0.0
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                response = self._http.request(method, url, **kwargs)
            except httpx.HTTPError as exc:
                # Not chained: the request may carry the secret or a token
                logger.warning("To Do: %s got no answer (%s)", what, type(exc).__name__)
                raise TodoError("Microsoft could not be reached.") from None
            if len(response.content) > MAX_RESPONSE_BYTES:
                raise TodoError("Microsoft sent an answer that is too large.")
            try:
                payload = response.json() if response.content else None
            except ValueError:
                payload = None
            if response.status_code not in THROTTLED_STATUSES:
                return response.status_code, payload
            pause = _retry_after(response.headers) or 2.0 * attempt
            if attempt == MAX_ATTEMPTS or waited + pause > MAX_WAIT:
                raise TodoThrottledError("Microsoft is limiting requests right now.")
            logger.info("To Do: %s throttled, waiting %.0f s", what, pause)
            self._sleep(pause)
            waited += pause
        raise TodoThrottledError("Microsoft is limiting requests right now.")  # not reached

    # ------------------------------------------------------------------ token

    def _refresh(self):
        status, payload = self._send(
            "POST",
            f"{LOGIN_ROOT}/{quote(self._tenant_id, safe='')}/oauth2/v2.0/token",
            what="token refresh",
            headers={"Accept": "application/json"},
            data={
                "grant_type": "refresh_token",
                "client_id": self._client_id,
                "client_secret": self._client_secret,
                "refresh_token": self.refresh_token,
                "scope": TODO_SCOPE,
            },
        )
        payload = payload if isinstance(payload, dict) else {}
        if status >= 400:
            # invalid_grant: expired, revoked or consent withdrawn. Only the error code is logged, never the text
            code = str(payload.get("error") or status)
            logger.warning("To Do: token refresh refused (%s)", code)
            if code in ("invalid_grant", "interaction_required", "consent_required"):
                raise TodoAuthError("Microsoft no longer accepts the sign-in; sign in with Microsoft again.")
            raise TodoError("Microsoft refused the token refresh.")
        token = payload.get("access_token")
        if not isinstance(token, str) or not token:
            raise TodoError("Microsoft answered without a token.")
        self._access_token = token
        if isinstance(payload.get("refresh_token"), str) and payload["refresh_token"]:
            self.refresh_token = payload["refresh_token"]

    def request(self, method, path_or_url, *, what, json=None, params=None):
        """A Graph call as the person. Refreshes the access token when needed (and once more on a 401)."""
        url = path_or_url if path_or_url.startswith("https://") else f"{GRAPH_ROOT}{path_or_url}"
        # The token only ever goes to Graph (a nextLink is followed only when it points there)
        if urlsplit(url).hostname != GRAPH_HOST:
            raise TodoError("Refused to send the token outside Microsoft Graph.")
        for attempt in (1, 2):
            if self._access_token is None:
                self._refresh()
            headers = {"Authorization": f"Bearer {self._access_token}", "Accept": "application/json"}
            body = None
            if json is not None:
                headers["Content-Type"] = "application/json"
                body = json_module.dumps(json)
            status, payload = self._send(method, url, what=what, headers=headers, content=body, params=params)
            if status == 401 and attempt == 1:
                self._access_token = None
                continue
            break
        if status == 404:
            raise TodoNotFoundError("The To Do list or task no longer exists.")
        if status == 401:
            raise TodoAuthError("Microsoft no longer accepts the sign-in; sign in with Microsoft again.")
        if status >= 400:
            code = (payload or {}).get("error", {}).get("code") if isinstance(payload, dict) else None
            logger.warning("To Do: %s answered %s (%s)", what, status, code or "no code")
            raise TodoError(f"Microsoft answered {status} to the {what}.")
        return payload if isinstance(payload, dict) else {}

    def _pages(self, path, *, what, params=None):
        url, query = path, params
        for _ in range(MAX_PAGES):
            payload = self.request("GET", url, what=what, params=query)
            yield from payload.get("value") or []
            url, query = payload.get("@odata.nextLink"), None
            if not url:
                return

    # ------------------------------------------------------------------ To Do

    def create_list(self, display_name):
        return self.request("POST", "/me/todo/lists", what="list creation", json={"displayName": display_name})["id"]

    def rename_list(self, list_id, display_name):
        self.request(
            "PATCH", f"/me/todo/lists/{quote(list_id, safe='')}", what="list rename", json={"displayName": display_name}
        )

    def delete_list(self, list_id):
        self.request("DELETE", f"/me/todo/lists/{quote(list_id, safe='')}", what="list deletion")

    def create_task(self, list_id, task):
        return self.request("POST", f"/me/todo/lists/{quote(list_id, safe='')}/tasks", what="task creation", json=task)[
            "id"
        ]

    def update_task(self, list_id, task_id, task):
        self.request(
            "PATCH",
            f"/me/todo/lists/{quote(list_id, safe='')}/tasks/{quote(task_id, safe='')}",
            what="task update",
            json=task,
        )

    def link_task(self, list_id, task_id, resource):
        """Adds a link (a linkedResource) to a task that is already there."""
        self.request(
            "POST",
            f"/me/todo/lists/{quote(list_id, safe='')}/tasks/{quote(task_id, safe='')}/linkedResources",
            what="task link",
            json=resource,
        )

    def delete_task(self, list_id, task_id):
        self.request(
            "DELETE",
            f"/me/todo/lists/{quote(list_id, safe='')}/tasks/{quote(task_id, safe='')}",
            what="task deletion",
        )

    def task_states(self, list_id):
        """Every task of the list by id: whether it is ticked off and its due day (see ``TaskState``)."""
        states = {}
        for task in self._pages(
            f"/me/todo/lists/{quote(list_id, safe='')}/tasks",
            what="task list",
            # No $select: Graph answers 400 when it names the title, which a task added in To Do needs
            params={"$top": "100"},
        ):
            if not (isinstance(task, dict) and task.get("id")):
                continue
            readable, due = due_day(task.get("dueDateTime"))
            states[task["id"]] = TaskState(
                completed=task.get("status") == "completed",
                due=due,
                due_readable=readable,
                title=str(task.get("title") or ""),
                importance=str(task.get("importance") or "normal"),
            )
        return states
