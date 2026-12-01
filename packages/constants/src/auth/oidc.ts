/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { TOidcProviderKey, TOidcProviderOption } from "@plane/types";

export type TOidcSettingField = {
  /** The setting without the provider prefix: `TENANT_ID` is stored as `ENTRA_TENANT_ID`. */
  name: string;
  label: string;
  /** `switch` is an on/off setting stored as "1" / "0". */
  type: "text" | "password" | "switch";
  /** The value shown for a switch that was never saved: "1" or "0". */
  defaultValue?: string;
  required?: boolean;
  placeholder?: string;
  description: string;
  /**
   * A switch of its own: shown after the others and never greyed out by the first switch (which otherwise rules
   * the switches after it).
   */
  standalone?: boolean;
};

/**
 * What the god-mode form of a single sign-on provider shows. Mirrors the specs of the server
 * (apps/api/plane/authentication/provider/oidc/providers.py): a new provider is one entry here.
 */
export type TOidcProviderDefinition = {
  key: TOidcProviderKey;
  /** Prefix of the instance settings, e.g. `ENTRA` for `IS_ENTRA_ENABLED` and `ENTRA_CLIENT_ID`. */
  prefix: string;
  name: string;
  description: string;
  icon: TOidcProviderOption["icon"];
  /** Where the client id and secret are created. */
  consoleUrl: string;
  consoleName: string;
  /** The settings between the client secret and the common ones. */
  fields: TOidcSettingField[];
};

export const OIDC_PROVIDER_DEFINITIONS: Record<TOidcProviderKey, TOidcProviderDefinition> = {
  entra: {
    key: "entra",
    prefix: "ENTRA",
    name: "Microsoft Entra ID",
    description:
      "Allow members of your Microsoft Entra tenant to log in or sign up for Pi-Plane with their work accounts.",
    icon: "microsoft",
    consoleUrl: "https://entra.microsoft.com/#view/Microsoft_AAD_RegisteredApps/ApplicationsListBlade",
    consoleName: "Microsoft Entra app registration",
    fields: [
      {
        name: "TENANT_ID",
        label: "Directory (tenant) ID",
        type: "text",
        required: true,
        placeholder: "11111111-2222-3333-4444-555555555555",
        description:
          'The GUID of your tenant, from the app registration overview. Only people of this tenant can sign in; domain names and "common" are not accepted.',
      },
      {
        name: "SYNC_GROUPS",
        label: "Read groups at sign-in",
        type: "switch",
        defaultValue: "0",
        description:
          "Mirror what Entra says about each person as user groups that are managed outside. Asks for the Microsoft Graph permission User.Read, which people grant at sign-in. The kinds below choose what becomes a group.",
      },
      {
        name: "GROUPS_SECURITY",
        label: "Security groups",
        type: "switch",
        defaultValue: "1",
        description: "Groups used to grant access, including mail-enabled security groups.",
      },
      {
        name: "GROUPS_MICROSOFT_365",
        label: "Microsoft 365 groups",
        type: "switch",
        defaultValue: "1",
        description: "Groups that back Teams and SharePoint team sites.",
      },
      {
        name: "GROUPS_DISTRIBUTION",
        label: "Distribution lists",
        type: "switch",
        defaultValue: "1",
        description: "Groups that only send mail to their members.",
      },
      {
        name: "GROUPS_ADMIN_UNITS",
        label: "Administrative units",
        type: "switch",
        defaultValue: "0",
        description:
          "The administrative units a person belongs to. Needs the Microsoft Graph delegated permission AdministrativeUnit.Read.All with admin consent; without it no unit is mirrored.",
      },
      {
        name: "GROUPS_DEPARTMENT",
        label: "Department",
        type: "switch",
        defaultValue: "0",
        description:
          "One group per department, from the department in the person's Entra profile. People without one are in none.",
      },
      {
        name: "GROUPS_COMPANY",
        label: "Company",
        type: "switch",
        defaultValue: "0",
        description:
          "One group per company, from the company name in the person's Entra profile. People without one are in none.",
      },
      {
        name: "GROUPS_OFFICE",
        label: "Office location",
        type: "switch",
        defaultValue: "0",
        description:
          "One group per office, from the office location in the person's Entra profile. People without one are in none.",
      },
      {
        name: "GROUPS_ORG_UNITS",
        label: "On-premises organizational unit",
        type: "switch",
        defaultValue: "0",
        description:
          "Nested groups of the Active Directory organizational units (OU) of the person's on-premises account, such as Poland > Sales; the person is in the innermost one. Only for people synced from on-premises Active Directory: blank for cloud-only accounts.",
      },
      {
        name: "SYNC_TODO",
        label: "Microsoft To Do",
        type: "switch",
        defaultValue: "0",
        standalone: true,
        description:
          "Put each person's work items in their Microsoft To Do, one list per project, and close a work item when it is ticked off there. Asks for the Microsoft Graph delegated permissions Tasks.ReadWrite and offline_access: grant admin consent for them before switching this on, or people are asked at sign-in. A person is connected the next time they sign in with Microsoft.",
      },
    ],
  },
  "google-oidc": {
    key: "google-oidc",
    prefix: "GOOGLE_OIDC",
    name: "Google (OpenID Connect)",
    description:
      "Allow members to log in or sign up for Pi-Plane with their Google accounts, optionally limited to one Google Workspace.",
    icon: "google",
    consoleUrl: "https://console.cloud.google.com/apis/credentials",
    consoleName: "Google Cloud OAuth client",
    fields: [
      {
        name: "HOSTED_DOMAIN",
        label: "Google Workspace domain",
        type: "text",
        placeholder: "example.com",
        description: "Optional. Only accounts of this Google Workspace domain can sign in.",
      },
    ],
  },
  oidc: {
    key: "oidc",
    prefix: "OIDC",
    name: "OpenID Connect",
    description:
      "Allow members to log in or sign up for Pi-Plane with any OpenID Connect provider (Keycloak, Okta, Authentik, ...).",
    icon: "key",
    consoleUrl: "",
    consoleName: "your identity provider",
    fields: [
      {
        name: "ISSUER_URL",
        label: "Issuer URL",
        type: "text",
        required: true,
        placeholder: "https://sso.example.com/realms/main",
        description:
          "The https issuer of the provider. Its /.well-known/openid-configuration is read from here. The provider must verify email addresses.",
      },
      {
        name: "DISPLAY_NAME",
        label: "Button label",
        type: "text",
        placeholder: "Single sign-on",
        description: "How the sign-in button is named.",
      },
    ],
  },
};

export const OIDC_PROVIDER_KEYS = Object.keys(OIDC_PROVIDER_DEFINITIONS) as TOidcProviderKey[];
