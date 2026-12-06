/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { TFilterOption } from "./use-filter-options";

const FIELD = "h-8 rounded-md border border-subtle bg-surface-1 px-2 text-13 text-primary";

/** A labelled native select with an "all" entry first */
export function FilterSelect(props: {
  label: string;
  allLabel: string;
  value: string | undefined;
  options: TFilterOption[];
  onChange: (value: string | undefined) => void;
}) {
  const { label, allLabel, value, options, onChange } = props;
  return (
    <label className="flex flex-col gap-1 text-11 text-tertiary">
      {label}
      <select className={FIELD} value={value ?? ""} onChange={(event) => onChange(event.target.value || undefined)}>
        <option value="">{allLabel}</option>
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </label>
  );
}

/** A labelled date field (`YYYY-MM-DD`) */
export function FilterDate(props: {
  label: string;
  value: string | undefined;
  onChange: (value: string | undefined) => void;
}) {
  const { label, value, onChange } = props;
  return (
    <label className="flex flex-col gap-1 text-11 text-tertiary">
      {label}
      <input
        type="date"
        className={FIELD}
        value={value ?? ""}
        onChange={(event) => onChange(event.target.value || undefined)}
      />
    </label>
  );
}
