/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { AlertTriangle, CalendarRange, Clock } from "lucide-react";
// plane imports
import { Switch } from "@makeplane/propel/components/switch";
import { Select } from "@plane/blocks/select";
import { useTranslation } from "@plane/i18n";
import type { TIssue, TWorkItemDateMode } from "@plane/types";
// components
import { SidebarPropertyListItem } from "@/components/common/layout/sidebar/property-list-item";
// helpers
import { DATE_MODE_LABEL_KEYS, WORK_ITEM_DATE_MODES, getDateMode } from "@/helpers/work-item-date-mode.helper";

type Props = {
  issue: TIssue;
  disabled?: boolean;
  onUpdate: (data: Partial<TIssue>) => Promise<void> | void;
};

type TModeOption = { key: TWorkItemDateMode; label: string };

/**
 * The date mode (which dates are firm, SPEC-03) and the "waiting on an external party" switch of a work item, in the
 * planning dates of its detail.
 */
export const WorkItemDateMode = observer(function WorkItemDateMode(props: Props) {
  const { issue, disabled, onUpdate } = props;
  const { t } = useTranslation();
  const mode = getDateMode(issue);
  const options: TModeOption[] = WORK_ITEM_DATE_MODES.map((key) => ({ key, label: t(DATE_MODE_LABEL_KEYS[key]) }));
  const selected = options.find((option) => option.key === mode) ?? options[0];
  const isDueDateMissing = mode === "deadline_known" && !issue.target_date;

  return (
    <>
      <SidebarPropertyListItem propertyKey="date_mode" icon={CalendarRange} label={t("date_modes.label")}>
        <div className="w-full" title={t("date_modes.help")} data-testid="work-item-date-mode">
          <Select<TModeOption>
            getValues={() => options}
            value={selected}
            onChange={(value) => {
              if (value !== mode) void onUpdate({ date_mode: value as TWorkItemDateMode });
            }}
            getOptionValue={(option) => option.key}
            getOptionLabel={(option) => option.label}
            showSearch={false}
            pinSelected={false}
            disabled={disabled}
          >
            <Select.Trigger variant="select-ghost-md">
              <span className="grow truncate">{selected.label}</span>
            </Select.Trigger>
          </Select>
        </div>
      </SidebarPropertyListItem>
      {isDueDateMissing && (
        <div className="flex items-start gap-2">
          <div className="w-30 shrink-0" />
          <p className="flex grow items-center gap-1 text-body-xs-regular text-warning-primary">
            <AlertTriangle className="size-3 shrink-0" />
            {t("date_modes.due_date_missing")}
          </p>
        </div>
      )}
      <SidebarPropertyListItem propertyKey="is_external_wait" icon={Clock} label={t("date_modes.external_wait")}>
        <div className="flex w-full items-center px-2" title={t("date_modes.external_wait_help")}>
          <Switch
            size="sm"
            checked={!!issue.is_external_wait}
            onCheckedChange={(checked) => void onUpdate({ is_external_wait: checked })}
            disabled={disabled}
            aria-label={t("date_modes.external_wait")}
            data-testid="work-item-external-wait"
          />
        </div>
      </SidebarPropertyListItem>
    </>
  );
});
