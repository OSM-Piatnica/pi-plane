# Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Progress of the target metric of a goal or an initiative.

The metric is a figure of its own (revenue, a rate, a count) entered by hand. It is never mixed into the work
progress, which counts work items (``plane.utils.initiatives``).
"""

from decimal import Decimal


def metric_progress(start, target, current):
    """How far the metric has travelled from ``start`` to ``target``, or None while it cannot be said.

    ``percent`` is the share of the way covered, from 0 to 100 (it does not go below 0 when the value moved away
    from the target, nor above 100 when the target was passed); ``reached`` says whether the target was reached or
    passed. A target below the start is a metric that should go down: the arithmetic is the same, and
    ``direction`` says ``down``. When start and target are equal there is no way to travel: ``direction`` is
    ``flat``, and the target is reached only while the current value equals it.

    None when the start, the target or the current value is empty.
    """
    if start is None or target is None or current is None:
        return None
    start, target, current = Decimal(start), Decimal(target), Decimal(current)
    if start == target:
        reached = current == target
        return {"percent": 100.0 if reached else 0.0, "reached": reached, "direction": "flat"}
    fraction = (current - start) / (target - start)
    percent = min(max(fraction * 100, Decimal(0)), Decimal(100))
    return {
        "percent": float(round(percent, 1)),
        "reached": fraction >= 1,
        "direction": "up" if target > start else "down",
    }
