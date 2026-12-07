# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Validation of remarks on document versions and their work item activity, without a database."""

import json
from types import SimpleNamespace
import uuid

import pytest

from plane.bgtasks.issue_activities_task import annotation_activity
from plane.utils.document_annotations import (
    MAX_BODY_LENGTH,
    AnnotationError,
    _document_version_id,
    clean_body,
    clean_geometry,
)


def _code(callable_, *args):
    with pytest.raises(AnnotationError) as caught:
        callable_(*args)
    return caught.value.code


@pytest.mark.unit
class TestCleanGeometry:
    def test_a_page_comment_has_no_coordinates(self):
        assert clean_geometry({"kind": "page", "page": 2, "x": 0.4}) == {
            "kind": "page",
            "page": 2,
            "x": 0.0,
            "y": 0.0,
            "w": 0.0,
            "h": 0.0,
        }

    def test_a_pin_keeps_its_point(self):
        geometry = clean_geometry({"kind": "pin", "page": 1, "x": 0.25, "y": 0.75})
        assert (geometry["x"], geometry["y"], geometry["w"], geometry["h"]) == (0.25, 0.75, 0.0, 0.0)

    def test_an_area_keeps_its_rectangle_and_rounding_slack_is_clamped(self):
        geometry = clean_geometry({"kind": "rect", "page": 1, "x": 0.5, "y": 1e-9 * -1, "w": 0.5, "h": 0.2})
        assert (geometry["x"], geometry["y"], geometry["w"], geometry["h"]) == (0.5, 0.0, 0.5, 0.2)

    @pytest.mark.parametrize(
        "data, code",
        [
            ({"kind": "reply", "page": 1}, "invalid_kind"),
            ({"kind": "circle", "page": 1}, "invalid_kind"),
            ({"kind": "page", "page": 0}, "invalid_page"),
            ({"kind": "page", "page": "1"}, "invalid_page"),
            ({"kind": "page", "page": True}, "invalid_page"),
            ({"kind": "pin", "page": 1, "x": 1.5, "y": 0.5}, "invalid_coordinates"),
            ({"kind": "pin", "page": 1, "x": "0.5", "y": 0.5}, "invalid_coordinates"),
            ({"kind": "pin", "page": 1, "x": float("nan"), "y": 0.5}, "invalid_coordinates"),
            ({"kind": "rect", "page": 1, "x": 0.1, "y": 0.1, "w": 0, "h": 0.2}, "invalid_coordinates"),
            ({"kind": "rect", "page": 1, "x": 0.8, "y": 0.1, "w": 0.3, "h": 0.2}, "invalid_coordinates"),
        ],
    )
    def test_invalid_remarks_are_refused(self, data, code):
        assert _code(clean_geometry, data) == code


@pytest.mark.unit
class TestCleanBody:
    def test_the_text_is_trimmed(self):
        assert clean_body("  Logo too small \n") == "Logo too small"

    @pytest.mark.parametrize("value", [None, "", "   ", 5, "x" * (MAX_BODY_LENGTH + 1)])
    def test_empty_or_long_texts_are_refused(self, value):
        assert _code(clean_body, value) == "invalid_body"


@pytest.mark.unit
class TestVersionId:
    def test_accepts_a_document_version_an_approval_version_or_an_id(self):
        version_id = uuid.uuid4()
        assert _document_version_id(version_id) == version_id
        assert _document_version_id(SimpleNamespace(pk=version_id)) == version_id
        assert _document_version_id(SimpleNamespace(pk=uuid.uuid4(), document_version_id=version_id)) == version_id


@pytest.mark.unit
class TestActivity:
    def _run(self, data):
        activities = []
        annotation_activity(
            requested_data=json.dumps(data),
            current_instance=None,
            issue_id=uuid.uuid4(),
            project_id=uuid.uuid4(),
            workspace_id=uuid.uuid4(),
            actor_id=uuid.uuid4(),
            issue_activities=activities,
            epoch=1,
        )
        return activities

    def test_records_the_action_document_version_and_page(self):
        annotation_id = str(uuid.uuid4())
        [activity] = self._run(
            {"action": "resolved", "annotation_id": annotation_id, "document": "Box.pdf", "version": 3, "page": 2}
        )
        assert activity.field == "annotation"
        assert activity.verb == "resolved"
        assert (activity.new_value, activity.old_value, activity.comment) == ("Box.pdf", "3", "2")
        assert str(activity.new_identifier) == annotation_id

    def test_an_unknown_action_records_nothing(self):
        assert self._run({"action": "exploded", "document": "Box.pdf"}) == []
