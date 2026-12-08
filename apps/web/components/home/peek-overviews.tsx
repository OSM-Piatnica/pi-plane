/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * Modified by Okręgowa Spółdzielnia Mleczarska w Piątnicy in 2026.
 * See the LICENSE file for details.
 */

import { lazy } from "react";
import { observer } from "mobx-react";
import { RenderOnceOpen } from "@/components/common/render-once-open";
import { useIssueDetail } from "@/hooks/store/use-issue-detail";

// fetched when a work item is first peeked: the peek view carries the rich text editor
const IssuePeekOverview = lazy(() =>
  import("@/components/issues/peek-overview").then((module) => ({ default: module.IssuePeekOverview }))
);

export const HomePeekOverviewsRoot = observer(function HomePeekOverviewsRoot() {
  const { peekIssue } = useIssueDetail();

  return <RenderOnceOpen isOpen={!!peekIssue}>{peekIssue ? <IssuePeekOverview /> : null}</RenderOnceOpen>;
});
