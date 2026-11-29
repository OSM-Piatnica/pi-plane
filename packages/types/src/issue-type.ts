/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { TLogoProps } from "./common";

export type TIssueTypePropertyType = "text" | "number" | "dropdown" | "boolean" | "date" | "member_picker";

export type TIssueTypeDropdownSelectMode = "single" | "multi";

export type TIssueTypeProperty = {
  id: string;
  title: string;
  description?: string;
  property_type: TIssueTypePropertyType;
  is_mandatory: boolean;
  is_active: boolean;
  sort_order?: number;
  options?: string[];
  select_mode?: TIssueTypeDropdownSelectMode;
  default_value?: string | number | boolean | string[] | null;
  /** Set by the server for a property a feature looks up (`procedure_ref`, `form_ref`); read-only. */
  key?: string | null;
  created_at?: string;
  updated_at?: string;
};

/** What the system does with a work item type. Set by the server; read-only for clients. */
export type TIssueTypeKind = "standard" | "epic" | "milestone" | "approval" | "review";

export type TIssueType = {
  id: string;
  name: string;
  description: string;
  /** HTML the create form puts into the description of a new work item of this type while it is empty. */
  description_template?: string | null;
  logo_props: TLogoProps;
  is_epic: boolean;
  /** Optional: data cached before the server sent kinds has none. Read it through `getIssueTypeKind`. */
  kind?: TIssueTypeKind;
  is_default: boolean;
  is_active: boolean;
  level: number;
  properties: TIssueTypeProperty[];
  project_ids: string[];
  created_at: string;
  updated_at: string;
};

export type TProjectIssueType = {
  id: string;
  issue_type_id: string;
  issue_type_detail?: TIssueType;
  level: number;
  is_default: boolean;
};

export type TIssueTypePropertyValueEntry = {
  property_id: string;
  title?: string;
  property_type?: TIssueTypePropertyType;
  is_mandatory?: boolean;
  options?: string[];
  select_mode?: TIssueTypeDropdownSelectMode;
  default_value?: unknown;
  value?: unknown;
};

export type TIssuePropertyValuesMap = Record<string, unknown>;

/** A ready-made type of the catalogue (`GET /api/workspaces/<slug>/issue-types/catalogue/`). */
export type TIssueTypeCatalogueEntry = {
  key: string;
  kind: TIssueTypeKind;
  name: string;
  description: string;
  logo_props: TLogoProps;
  description_template: string;
  properties: Pick<TIssueTypeProperty, "title" | "property_type" | "description" | "options" | "select_mode">[];
  /** The workspace's type that already stands for this entry; adding the entry again does not make another */
  existing_type_id: string | null;
};

export type TIssueTypeCatalogueResult = {
  key: string;
  /** `updated`: the workspace's milestone type got the catalogue's icon, template or properties where it had none */
  status: "created" | "exists" | "updated";
  issue_type: TIssueType;
};
