# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""
Every background task of the code is known to the worker. A task module that only a web view imports (lazily, inside
a function) is never imported by the worker, which then discards the message with "Received unregistered task"; the
work is silently lost. Listing the module in ``CELERY_IMPORTS`` is what registers it.
"""

import ast
from pathlib import Path

import pytest

import plane
from plane.celery import app

PLANE_DIR = Path(plane.__file__).resolve().parent


def _is_task_decorator(decorator: ast.expr) -> bool:
    name = ast.unparse(decorator)
    return "shared_task" in name or name.startswith("app.task")


def _tasks_in_source():
    """The dotted names of every function decorated as a Celery task in a ``bgtasks`` package or ``tasks.py``."""
    files = [*PLANE_DIR.glob("**/bgtasks/*.py"), *PLANE_DIR.glob("**/tasks.py")]
    names = []
    for file in sorted(files):
        module = ".".join(("plane", *file.relative_to(PLANE_DIR).with_suffix("").parts))
        for node in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and any(
                _is_task_decorator(decorator) for decorator in node.decorator_list
            ):
                names.append(f"{module}.{node.name}")
    return names


@pytest.mark.unit
def test_every_task_of_the_code_is_registered_in_the_worker():
    # what a worker does at start: it imports CELERY_IMPORTS and the tasks.py of the installed apps
    app.loader.import_default_modules()
    declared = _tasks_in_source()

    assert declared, "no task found: the search no longer matches how tasks are declared"
    unregistered = sorted(set(declared) - set(app.tasks))
    assert not unregistered, f"missing from CELERY_IMPORTS, the worker would discard them: {unregistered}"
