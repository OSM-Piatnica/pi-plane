/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useEffect, useRef } from "react";
import { observer } from "mobx-react";
import { IssuePeekOverview } from "@/components/issues/peek-overview";
import { useIssueDetail } from "@/hooks/store/use-issue-detail";

/**
 * The peek view of the Projects app, used by Lite to open a work item until its simple detail (step E3) exists.
 * `onClose` runs when the peek view closes, so the lists can pick up what was changed in it.
 */
export const LitePeekOverview = observer(function LitePeekOverview(props: { onClose: () => void }) {
  const { onClose } = props;
  const { peekIssue } = useIssueDetail();
  const isOpen = !!peekIssue;
  const wasOpen = useRef(isOpen);

  useEffect(() => {
    if (wasOpen.current && !isOpen) onClose();
    wasOpen.current = isOpen;
  }, [isOpen, onClose]);

  return isOpen ? <IssuePeekOverview /> : null;
});
