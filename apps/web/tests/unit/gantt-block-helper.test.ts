/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { describe, expect, it } from "vitest";
import { getGanttBlockShape, getPartialMarkerSide, showEpicProgressText } from "../../helpers/gantt-block.helper";

describe("getGanttBlockShape", () => {
  it("draws a bar when both ends are set", () => {
    expect(getGanttBlockShape({ startDate: "2026-01-01", finishDate: "2026-01-05" }, false)).toBe("bar");
  });

  it("draws a bar when no end is set", () => {
    expect(getGanttBlockShape({ startDate: null, finishDate: undefined }, false)).toBe("bar");
  });

  it("draws a marker for only a start or only a finish", () => {
    expect(getGanttBlockShape({ startDate: "2026-01-01", finishDate: null }, false)).toBe("partial-marker");
    expect(getGanttBlockShape({ startDate: undefined, finishDate: "2026-01-05" }, false)).toBe("partial-marker");
  });

  it("keeps the bar of a rolled-up work item with one end", () => {
    expect(getGanttBlockShape({ startDate: "2026-01-01", finishDate: null }, true)).toBe("bar");
  });
});

describe("getPartialMarkerSide", () => {
  it("names the end that is set", () => {
    expect(getPartialMarkerSide("2026-01-01")).toBe("start-only");
    expect(getPartialMarkerSide(null)).toBe("finish-only");
    expect(getPartialMarkerSide(undefined)).toBe("finish-only");
  });
});

describe("showEpicProgressText", () => {
  it("needs two days", () => {
    expect(showEpicProgressText(0)).toBe(false);
    expect(showEpicProgressText(1)).toBe(false);
    expect(showEpicProgressText(2)).toBe(true);
  });
});
