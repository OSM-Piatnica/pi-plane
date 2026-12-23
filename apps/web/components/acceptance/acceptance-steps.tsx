/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
// plane imports
import { Button } from "@makeplane/propel/components/button";
import { useTranslation } from "@plane/i18n";
import {
  cn,
  describeUnlock,
  getMissingPrerequisites,
  canDelegateStep,
  getTodayISO,
  isStepOverdue,
  ruleStepOfRow,
} from "@plane/utils";
import type { TApprovalStepRow } from "@plane/utils";
// hooks
import { useMember } from "@/hooks/store/use-member";
import { useLocalizedDates } from "@/hooks/use-localized-dates";
// local imports
import { Tip } from "./tip";

type TProps = {
  rows: TApprovalStepRow[];
  /** The latest version of an open acceptance: steps can be approved here. Older versions are read-only. */
  isCurrent: boolean;
  /** Corrections were requested on the latest version: no step can be approved until a new version is added. */
  isPaused: boolean;
  /** The steps the person may approve now. */
  approvableIds: string[];
  /** The steps the person may hand to someone else (C8a). */
  delegableIds?: string[];
  /** The step being approved right now. */
  busyStepId?: string;
  onApprove: (stepId: string) => void;
  onDelegate?: (stepId: string) => void;
};

const CIRCLE_BASE = "flex size-6 shrink-0 items-center justify-center rounded-full text-12 font-medium";

/** The steps of an acceptance, or of one of its versions, with their status, approver, due date and decision. */
export const AcceptanceSteps = observer(function AcceptanceSteps(props: TProps) {
  const { rows, isCurrent, isPaused, approvableIds, delegableIds, busyStepId, onApprove, onDelegate } = props;
  const { t } = useTranslation();
  const { getUserDetails } = useMember();
  const { formatDate, formatTime } = useLocalizedDates();
  const today = getTodayISO();
  const approvable = new Set(approvableIds);
  const rules = rows.map(ruleStepOfRow);
  const nameOf = (id: string | null) => (id ? (getUserDetails(id)?.display_name ?? "") : "");
  const when = (value: string) => `${formatDate(value)} ${formatTime(value)}`;

  const unlockText = (row: TApprovalStepRow) => {
    const description = describeUnlock(rules, ruleStepOfRow(row));
    switch (description.kind) {
      case "always":
        return t("approval.unlock.always");
      case "sequential":
        return t("approval.unlock.sequential");
      case "from_start":
        return t("approval.unlock.from_start");
      default:
        return t("approval.unlock.after", {
          steps: description.stepIds
            .map((id) => rows.find((other) => other.id === id)?.name ?? t("approval.removed_step"))
            .join(" + "),
        });
    }
  };

  const stateTip = (row: TApprovalStepRow) => {
    if (row.status === "available") return t("approval.tooltips.state_available");
    if (row.status === "incomplete") return t("approval.tooltips.state_incomplete");
    if (row.status === "paused") return t("approval.tooltips.state_paused");
    return t("approval.tooltips.state_waiting");
  };

  const stateText = (row: TApprovalStepRow) => {
    if (row.status === "available") return t("approval.step_state.available");
    if (row.status === "incomplete") return t("approval.step_state.incomplete");
    if (row.status === "paused") return t("approval.step_state.paused");
    const missing = getMissingPrerequisites(rows, row).map((other) => other.name);
    return missing.length > 0 ? t("approval.step_state.waiting_for", { steps: missing.join(", ") }) : "";
  };

  return (
    <ol className="space-y-2" data-testid="acceptance-steps">
      {rows.map((row, index) => {
        const decision = row.decision;
        const approved = row.status === "approved";
        const canApprove = isCurrent && !isPaused && approvable.has(row.id);
        const overdue = isStepOverdue(row, today);
        return (
          <li
            key={row.id}
            data-testid="acceptance-step"
            data-status={row.status}
            className={cn(
              "flex items-start gap-3 rounded-md border border-subtle p-3",
              approved && "bg-success-subtle",
              row.status === "available" && "border-accent-strong"
            )}
          >
            <span
              className={cn(
                CIRCLE_BASE,
                approved ? "bg-success-primary text-on-color" : "bg-layer-1 text-secondary",
                row.status === "available" && "bg-accent-primary text-on-color"
              )}
              aria-hidden
            >
              {approved ? "✓" : index + 1}
            </span>
            <div className="min-w-0 flex-1 space-y-0.5">
              <p className="truncate text-body-sm-medium text-primary">{row.name}</p>
              <p className="text-body-xs-regular text-secondary">
                {nameOf(row.approverId)}
                {row.dueDate && (
                  <>
                    {" · "}
                    <span className={cn(overdue && "text-danger-primary")}>
                      {t("approval.due_on", { date: formatDate(row.dueDate) })}
                    </span>
                  </>
                )}
              </p>
              <Tip label={t("approval.tooltips.unlock")}>
                <p className="text-body-xs-regular text-tertiary">
                  {t("approval.unlock_line", { rule: unlockText(row) })}
                </p>
              </Tip>
              <Tip label={row.restart ? t("approval.tooltips.restart_on") : t("approval.tooltips.restart_off")}>
                <p className="text-body-xs-regular text-tertiary">
                  {row.restart ? t("approval.restart_on") : t("approval.restart_off")}
                </p>
              </Tip>
              {decision ? (
                <p className="text-body-xs-regular text-tertiary" data-testid="acceptance-decision">
                  {t("approval.decided_by", { name: nameOf(decision.decided_by), date: when(decision.decided_at) })}
                  {decision.carried && ` · ${t("approval.carried_from", { version: decision.source_version ?? "" })}`}
                </p>
              ) : (
                <Tip label={stateTip(row)}>
                  <p
                    className={cn(
                      "text-body-xs-medium text-tertiary",
                      row.status === "available" && "text-accent-primary",
                      row.status === "paused" && "text-danger-primary"
                    )}
                  >
                    {stateText(row)}
                  </p>
                </Tip>
              )}
            </div>
            <div className="flex shrink-0 flex-col items-end gap-1.5">
              {canApprove && (
                <Tip label={t("approval.tooltips.approve")}>
                  <Button
                    variant="primary"
                    size="sm"
                    stretch="auto"
                    label={t("approve")}
                    aria-label={t("approval.approve_step", { name: row.name })}
                    loading={busyStepId === row.id}
                    disabled={!!busyStepId}
                    onClick={() => onApprove(row.id)}
                  />
                </Tip>
              )}
              {onDelegate && !approved && canDelegateStep(delegableIds, row.id, isCurrent) && (
                <Tip label={t("approval.tooltips.delegate")}>
                  <Button
                    variant="tertiary"
                    size="sm"
                    stretch="auto"
                    label={t("approval.delegate.action")}
                    aria-label={t("approval.delegate.action_aria", { name: row.name })}
                    disabled={!!busyStepId}
                    onClick={() => onDelegate(row.id)}
                  />
                </Tip>
              )}
            </div>
          </li>
        );
      })}
    </ol>
  );
});
