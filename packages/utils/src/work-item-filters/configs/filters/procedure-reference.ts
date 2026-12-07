/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

// plane imports
import type { TFilterProperty, TProcedureReferenceKey, TSupportedOperators } from "@plane/types";
import { EQUALITY_OPERATOR, COLLECTION_OPERATOR } from "@plane/types";
// local imports
import type { TCreateFilterConfigParams, IFilterIconConfig, TCreateFilterConfig } from "../../../rich-filters";
import {
  createFilterConfig,
  createOperatorConfigEntry,
  getMultiSelectConfig,
  translateFilterLabel,
} from "../../../rich-filters";

// ------------ Procedure reference filters ------------

/**
 * Procedure reference filter specific params
 */
export type TCreateProcedureReferenceFilterParams = TCreateFilterConfigParams &
  IFilterIconConfig<string> & {
    /** The values that occur in the project (see `getProcedureReferenceValues`). */
    values: string[];
  };

/** The translation key and English fallback of the label of each filter. */
const PROCEDURE_REFERENCE_FILTER_LABELS: Record<TProcedureReferenceKey, { key: string; fallback: string }> = {
  procedure_ref: { key: "procedure_reference.procedure_ref", fallback: "Procedure step" },
  form_ref: { key: "procedure_reference.form_ref", fallback: "Form" },
};

/**
 * Helper to get the multi select config of a procedure reference filter: the values that occur
 * @param params - The filter params
 * @returns The multi select config
 */
export const getProcedureReferenceMultiSelectConfig = (
  params: TCreateProcedureReferenceFilterParams,
  singleValueOperator: TSupportedOperators
) =>
  getMultiSelectConfig<string, string, string>(
    {
      items: params.values,
      getId: (value) => value,
      getLabel: (value) => value,
      getValue: (value) => value,
      getIconData: (value) => value,
    },
    {
      singleValueOperator,
      ...params,
    },
    {
      getOptionIcon: params.getOptionIcon,
    }
  );

/**
 * Get a procedure reference filter config: work items whose "Procedure step" (key "procedure_ref") or "Form"
 * (key "form_ref") property holds one of the chosen values
 * @template K - The filter key
 * @param key - The filter key to use
 * @returns A function that takes parameters and returns the filter config
 */
export const getProcedureReferenceFilterConfig =
  <P extends TFilterProperty>(
    key: P & TProcedureReferenceKey
  ): TCreateFilterConfig<P, TCreateProcedureReferenceFilterParams> =>
  (params: TCreateProcedureReferenceFilterParams) =>
    createFilterConfig<P>({
      id: key,
      label: translateFilterLabel(
        params.t,
        PROCEDURE_REFERENCE_FILTER_LABELS[key].key,
        PROCEDURE_REFERENCE_FILTER_LABELS[key].fallback
      ),
      ...params,
      icon: params.filterIcon,
      supportedOperatorConfigsMap: new Map([
        createOperatorConfigEntry(COLLECTION_OPERATOR.IN, params, (updatedParams) =>
          getProcedureReferenceMultiSelectConfig(updatedParams, EQUALITY_OPERATOR.EXACT)
        ),
      ]),
    });
