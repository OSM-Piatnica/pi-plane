/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import { Button } from "@makeplane/propel/components/button";
import { Input, InputGroup } from "@makeplane/propel/components/input";
import { useTranslation } from "@plane/i18n";
// helpers
import { looksLikeSharePointAddress } from "@/helpers/sharepoint-attachment";

type Props = {
  isLinking: boolean;
  /** False for a library without an address: a file cannot be found by its address then. */
  isEnabled: boolean;
  onLink: (url: string) => void;
};

/** Paste the address of a file in the project's library. The API checks that it is in the library. */
export function SharePointUrlForm(props: Props) {
  const { isLinking, isEnabled, onLink } = props;
  const { t } = useTranslation();
  const [url, setUrl] = useState("");
  const [touched, setTouched] = useState(false);
  const looksRight = looksLikeSharePointAddress(url);
  const showInvalid = touched && url.trim() !== "" && !looksRight;

  return (
    <form
      className="flex flex-col gap-2"
      onSubmit={(event) => {
        event.preventDefault();
        if (looksRight && isEnabled) onLink(url.trim());
      }}
    >
      <label htmlFor="sharepoint-file-url" className="text-13 text-secondary">
        {t("sharepoint_attachments.url_label")}
      </label>
      <InputGroup size="2xl">
        <Input
          size="2xl"
          id="sharepoint-file-url"
          value={url}
          disabled={!isEnabled}
          onChange={(event) => setUrl(event.target.value)}
          onBlur={() => setTouched(true)}
          placeholder="https://contoso.sharepoint.com/sites/Projects/Shared Documents/…"
          autoComplete="off"
        />
      </InputGroup>
      <p className="text-11 text-tertiary">
        {isEnabled ? t("sharepoint_attachments.url_hint") : t("sharepoint_attachments.errors.url_unavailable")}
      </p>
      {showInvalid && (
        <p role="alert" className="text-11 text-danger-primary">
          {t("sharepoint_attachments.url_invalid")}
        </p>
      )}
      <div>
        <Button
          size="md"
          stretch="auto"
          variant="primary"
          type="submit"
          loading={isLinking}
          disabled={!looksRight || !isEnabled || isLinking}
          label={t("sharepoint_attachments.link_action")}
        />
      </div>
    </form>
  );
}
