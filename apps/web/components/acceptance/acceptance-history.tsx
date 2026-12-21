/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import useSWR from "swr";
// plane imports
import { useTranslation } from "@plane/i18n";
import { getApprovalEventParams, getDelegationParties } from "@plane/utils";
// hooks
import { useApproval } from "@/hooks/store/use-approval";
import { useMember } from "@/hooks/store/use-member";
import { useLocalizedDates } from "@/hooks/use-localized-dates";

type TProps = {
  workspaceSlug: string;
  projectId: string;
  issueId: string;
  /** Read again when the acceptance moves on (a decision, a version, a change of the workflow). */
  revision: string;
};

/** The history of an acceptance, newest first, from the append-only events of the server. */
export const AcceptanceHistory = observer(function AcceptanceHistory(props: TProps) {
  const { workspaceSlug, projectId, issueId, revision } = props;
  const { t } = useTranslation();
  const store = useApproval();
  const { getUserDetails } = useMember();
  const { formatDate, formatTime } = useLocalizedDates();
  const { isLoading, error } = useSWR(
    `ACCEPTANCE_EVENTS_${workspaceSlug}_${projectId}_${issueId}_${revision}`,
    () => store.fetchEvents(workspaceSlug, projectId, issueId),
    { revalidateOnFocus: false }
  );
  const events = store.getEvents(issueId);

  if (!events) {
    return (
      <p className="text-body-xs-regular text-tertiary">
        {error ? t("approval.history.load_error") : isLoading ? t("loading") : null}
      </p>
    );
  }
  if (events.length === 0) return <p className="text-body-xs-regular text-tertiary">{t("approval.history.empty")}</p>;

  return (
    <ul className="space-y-2" data-testid="acceptance-history">
      {events.map((event) => {
        const params = getApprovalEventParams(event);
        const actor = event.actor ? (getUserDetails(event.actor)?.display_name ?? "") : "";
        const key = `approval.history.${event.verb}`;
        const parties = getDelegationParties(event);
        const nameOf = (id: string) => (id ? (getUserDetails(id)?.display_name ?? "") : "");
        const text = t(key, { ...params, actor, from: nameOf(parties.from), to: nameOf(parties.to) });
        return (
          <li key={event.id} className="rounded-md border border-subtle p-2.5" data-testid="acceptance-event">
            <p className="text-body-xs-regular text-primary">{text === key ? event.verb : text}</p>
            {event.verb === "file_removed" && params.reason && (
              <p className="mt-1 text-body-xs-regular whitespace-pre-wrap text-secondary">
                {t("approval.file_removed.reason", { reason: params.reason })}
              </p>
            )}
            {event.verb === "corrections_requested" && params.comment && (
              <p className="mt-1 text-body-xs-regular whitespace-pre-wrap text-secondary">{params.comment}</p>
            )}
            <p className="mt-0.5 text-12 text-tertiary">
              {formatDate(event.created_at)} {formatTime(event.created_at)}
            </p>
          </li>
        );
      })}
    </ul>
  );
});
