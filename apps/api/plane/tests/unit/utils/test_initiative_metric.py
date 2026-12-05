# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Progress of the target metric of a goal: a figure of its own, never mixed into the work progress."""

from decimal import Decimal

import pytest

from plane.utils.initiative_metric import metric_progress


@pytest.mark.unit
class TestMetricProgress:
    def test_the_share_of_the_way_from_start_to_target(self):
        assert metric_progress(Decimal("100"), Decimal("200"), Decimal("125")) == {
            "percent": 25.0,
            "reached": False,
            "direction": "up",
        }

    def test_a_target_below_the_start_is_a_metric_that_should_go_down(self):
        result = metric_progress(Decimal("10"), Decimal("2"), Decimal("6"))

        assert result == {"percent": 50.0, "reached": False, "direction": "down"}

    def test_the_target_is_reached_when_it_is_met_or_passed(self):
        assert metric_progress(Decimal("0"), Decimal("50"), Decimal("50"))["reached"] is True
        assert metric_progress(Decimal("0"), Decimal("50"), Decimal("80")) == {
            "percent": 100.0,
            "reached": True,
            "direction": "up",
        }
        assert metric_progress(Decimal("10"), Decimal("2"), Decimal("1"))["percent"] == 100.0

    def test_a_value_that_moved_away_from_the_target_shows_zero_not_a_negative_share(self):
        assert metric_progress(Decimal("100"), Decimal("200"), Decimal("80"))["percent"] == 0.0
        assert metric_progress(Decimal("10"), Decimal("2"), Decimal("15"))["percent"] == 0.0

    def test_decimals_are_kept_and_the_percentage_is_rounded_to_one_place(self):
        result = metric_progress(Decimal("0.5"), Decimal("1.5"), Decimal("0.8333"))

        assert result["percent"] == 33.3

    def test_equal_start_and_target_have_nothing_to_travel(self):
        assert metric_progress(Decimal("5"), Decimal("5"), Decimal("5")) == {
            "percent": 100.0,
            "reached": True,
            "direction": "flat",
        }
        assert metric_progress(Decimal("5"), Decimal("5"), Decimal("4")) == {
            "percent": 0.0,
            "reached": False,
            "direction": "flat",
        }

    @pytest.mark.parametrize(
        "start,target,current",
        [(None, Decimal(1), Decimal(1)), (Decimal(0), None, Decimal(1)), (Decimal(0), Decimal(1), None)],
    )
    def test_an_empty_value_gives_no_figure(self, start, target, current):
        assert metric_progress(start, target, current) is None

    def test_a_current_value_of_zero_is_a_value(self):
        assert metric_progress(Decimal("0"), Decimal("10"), Decimal("0")) == {
            "percent": 0.0,
            "reached": False,
            "direction": "up",
        }
