# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The feature switches a new project starts with, set per workspace.

``Workspace.project_feature_defaults`` holds only what an admin has changed; every other switch takes its value from
``PROJECT_FEATURE_DEFAULTS``. The defaults fill in what a create request leaves out, so a value that was sent wins.
"""

# Project field -> value in a workspace that has not changed it
PROJECT_FEATURE_DEFAULTS = {
    "cycle_view": False,
    "module_view": True,
    "issue_views_view": True,
    "page_view": False,
    "intake_view": False,
    "is_time_tracking_enabled": False,
    "is_issue_type_enabled": False,
}


def effective_project_feature_defaults(workspace):
    """Every switch with the value a new project of this workspace gets."""
    stored = workspace.project_feature_defaults or {}
    return {key: stored.get(key, value) for key, value in PROJECT_FEATURE_DEFAULTS.items()}


def with_project_feature_defaults(data, workspace):
    """The create request's data, with the workspace's value for each switch it does not mention."""
    return {**effective_project_feature_defaults(workspace), **data}
