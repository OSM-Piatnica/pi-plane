/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { buildLiteCalendarStrip } from "@/helpers/lite-board";
import { useLite } from "@/hooks/store/use-lite";
import { useLocalizedDates } from "@/hooks/use-localized-dates";
import { useStartOfTheWeek } from "@/hooks/use-start-of-the-week";

type Props = {
  today: string;
  /** The day chosen as the quick add's due date, `YYYY-MM-DD` or "" */
  selectedDate: string;
  onSelectDate: (date: string) => void;
};

/**
 * A compact strip of two weeks from the start of this week: the number of open work items due each day. A day
 * can be picked as the due date of the next quick add.
 */
export const LiteCalendarStrip = observer(function LiteCalendarStrip(props: Props) {
  const { today, selectedDate, onSelectDate } = props;
  const { t } = useTranslation();
  const { formatDateAs, formatDate } = useLocalizedDates();
  const { boardIssues } = useLite();
  const weekStartsOn = useStartOfTheWeek() as number as 0 | 1 | 2 | 3 | 4 | 5 | 6;
  const days = buildLiteCalendarStrip(today, boardIssues ?? [], weekStartsOn);

  return (
    <section aria-label={t("lite.calendar.title")} className="flex flex-col gap-1">
      <h2 className="text-13 font-semibold text-primary">{t("lite.calendar.title")}</h2>
      <ol className="grid grid-cols-7 gap-1">
        {days.map((day) => {
          const count = day.issues.length;
          const isSelected = day.date === selectedDate;
          return (
            <li key={day.date}>
              <button
                type="button"
                onClick={() => onSelectDate(isSelected ? "" : day.date)}
                aria-pressed={isSelected}
                aria-label={t("lite.calendar.day_label", { date: formatDate(day.date), count })}
                title={day.issues.map((issue) => issue.name).join("\n") || undefined}
                className={cn(
                  "flex w-full flex-col items-center rounded-md border border-subtle px-1 py-1 text-12 hover:bg-layer-transparent-hover",
                  day.isWeekend ? "bg-layer-2" : "bg-surface-1",
                  day.isToday && "border-accent-strong",
                  isSelected && "bg-accent-subtle"
                )}
              >
                <span className="text-tertiary">{formatDateAs(day.date, "EEEEEE")}</span>
                <span className={cn("font-medium text-primary", day.isToday && "text-accent-primary")}>
                  {formatDateAs(day.date, "d")}
                </span>
                <span className={cn("min-h-4 text-11", count > 0 ? "font-semibold text-primary" : "text-placeholder")}>
                  {count > 0 ? count : "·"}
                </span>
              </button>
            </li>
          );
        })}
      </ol>
    </section>
  );
});
