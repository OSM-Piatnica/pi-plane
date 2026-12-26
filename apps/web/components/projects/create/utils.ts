/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * Modified by Okręgowa Spółdzielnia Mleczarska w Piątnicy in 2026.
 * See the LICENSE file for details.
 */

import { RANDOM_EMOJI_CODES } from "@plane/constants";
import type { IProject, TProjectFeatureDefaults } from "@plane/types";
import { getRandomCoverImage } from "@/helpers/cover-image.helper";
import { RELATION_TOGGLE_DEFAULTS } from "@/helpers/relation-type-toggles";
import { RESCHEDULE_OFFER_DEFAULT } from "@/helpers/reschedule";

/** For a workspace that has not loaded yet; keep in step with apps/api/plane/utils/project_feature_defaults.py. */
export const PROJECT_FEATURE_DEFAULTS: TProjectFeatureDefaults = {
  cycle_view: false,
  module_view: true,
  issue_views_view: true,
  page_view: false,
  intake_view: false,
  is_time_tracking_enabled: false,
  is_issue_type_enabled: false,
};

/** The form's name for each switch: the project calls intake "inbox_view" there. */
const toFormFeatures = ({ intake_view, ...features }: TProjectFeatureDefaults) => ({
  ...features,
  inbox_view: intake_view,
});

export const getProjectFormValues = (
  featureDefaults: TProjectFeatureDefaults = PROJECT_FEATURE_DEFAULTS
): Partial<IProject> => ({
  cover_image_url: getRandomCoverImage(),
  description: "",
  logo_props: {
    in_use: "emoji",
    emoji: {
      value: RANDOM_EMOJI_CODES[Math.floor(Math.random() * RANDOM_EMOJI_CODES.length)],
    },
  },
  identifier: "",
  name: "",
  network: 2,
  project_lead: null,
  ...toFormFeatures(featureDefaults),
  is_parent_completion_rule_enabled: false,
  is_blocked_status_rule_enabled: false,
  is_assignee_edit_rule_enabled: false,
  is_reschedule_offer_enabled: RESCHEDULE_OFFER_DEFAULT,
  ...RELATION_TOGGLE_DEFAULTS,
});
