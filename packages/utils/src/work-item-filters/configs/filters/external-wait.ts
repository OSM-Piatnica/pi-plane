/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

// plane imports
import type { TFilterProperty } from "@plane/types";
import { EQUALITY_OPERATOR } from "@plane/types";
// local imports
import type { TCreateFilterConfigParams, IFilterIconConfig, TCreateFilterConfig } from "../../../rich-filters";
import {
  createFilterConfig,
  getSingleSelectConfig,
  createOperatorConfigEntry,
  translateFilterLabel,
} from "../../../rich-filters";

// ------------ External wait filter ------------

/** The two answers of the filter: waiting on an external party, or not. The values are what the API reads. */
export const EXTERNAL_WAIT_FILTER_OPTIONS = [
  { value: "true", i18n_title: "yes", title: "Yes" },
  { value: "false", i18n_title: "no", title: "No" },
] as const;

export type TCreateExternalWaitFilterParams = TCreateFilterConfigParams & IFilterIconConfig<string>;

export const getExternalWaitSingleSelectConfig = (params: TCreateExternalWaitFilterParams) =>
  getSingleSelectConfig<(typeof EXTERNAL_WAIT_FILTER_OPTIONS)[number], string, string>(
    {
      items: [...EXTERNAL_WAIT_FILTER_OPTIONS],
      getId: (option) => option.value,
      getLabel: (option) => translateFilterLabel(params.t, option.i18n_title, option.title),
      getValue: (option) => option.value,
      getIconData: (option) => option.value,
    },
    params,
    { getOptionIcon: params.getOptionIcon }
  );

/**
 * The "waiting on external parties" filter (SPEC-03): work items marked as a wait on someone outside the
 * organisation (`is_external_wait`), or the others.
 */
export const getExternalWaitFilterConfig =
  <P extends TFilterProperty>(key: P): TCreateFilterConfig<P, TCreateExternalWaitFilterParams> =>
  (params: TCreateExternalWaitFilterParams) =>
    createFilterConfig<P>({
      id: key,
      label: translateFilterLabel(params.t, "date_modes.external_wait_filter", "Waiting on external parties"),
      ...params,
      icon: params.filterIcon,
      supportedOperatorConfigsMap: new Map([
        createOperatorConfigEntry(EQUALITY_OPERATOR.EXACT, params, (updatedParams) =>
          getExternalWaitSingleSelectConfig(updatedParams)
        ),
      ]),
    });
