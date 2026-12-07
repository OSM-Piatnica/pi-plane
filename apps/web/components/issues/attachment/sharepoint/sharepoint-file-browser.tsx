/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useTranslation } from "@plane/i18n";
import { convertBytesToSize } from "@plane/utils";
import type { TDocumentBrowseEntry } from "@plane/types";
// helpers
import { getBreadcrumbs } from "@/helpers/sharepoint-attachment";
// local imports
import { useSharePointBrowse } from "./use-sharepoint-browse";

type Props = {
  workspaceSlug: string;
  projectId: string;
  issueId: string;
  libraryName: string;
  isLinking: boolean;
  onPick: (entry: TDocumentBrowseEntry) => void;
};

function Crumbs(props: { path: string; rootName: string; onOpen: (path: string) => void }) {
  const crumbs = getBreadcrumbs(props.path, props.rootName);
  return (
    <nav aria-label={props.rootName} className="flex flex-wrap items-center gap-1 text-13 text-secondary">
      {crumbs.map((crumb, index) => (
        <span key={crumb.path} className="flex items-center gap-1">
          {index > 0 && <span aria-hidden="true">/</span>}
          {index === crumbs.length - 1 ? (
            <span className="font-medium text-primary">{crumb.name}</span>
          ) : (
            <button type="button" className="hover:underline" onClick={() => props.onOpen(crumb.path)}>
              {crumb.name}
            </button>
          )}
        </span>
      ))}
    </nav>
  );
}

function EntryRow(props: { entry: TDocumentBrowseEntry; disabled: boolean; onOpen: () => void; onPick: () => void }) {
  const { entry, disabled, onOpen, onPick } = props;
  const { t } = useTranslation();
  if (entry.is_folder) {
    return (
      <li>
        <button type="button" className="w-full px-3 py-2 text-left text-13 hover:bg-surface-2" onClick={onOpen}>
          {entry.name}
          <span className="sr-only"> ({t("sharepoint_attachments.folder")})</span>
          <span aria-hidden="true">/</span>
        </button>
      </li>
    );
  }
  const linkable = entry.linkable === true;
  return (
    <li className="flex items-center justify-between gap-3 px-3 py-2 text-13">
      <div className="min-w-0">
        <p className={linkable ? "truncate text-primary" : "truncate text-placeholder"}>{entry.name}</p>
        <p className="text-11 text-tertiary">
          {convertBytesToSize(entry.size ?? 0)}
          {!linkable && ` · ${t("sharepoint_attachments.not_linkable")}`}
        </p>
      </div>
      <button
        type="button"
        className="shrink-0 rounded-md px-2 py-1 text-13 text-accent-primary hover:bg-surface-2 disabled:opacity-50"
        disabled={!linkable || disabled}
        onClick={onPick}
      >
        {t("sharepoint_attachments.link_action")}
      </button>
    </li>
  );
}

/** Folders and files of the project's SharePoint library, to pick one file to link. */
export function SharePointFileBrowser(props: Props) {
  const { workspaceSlug, projectId, issueId, libraryName, isLinking, onPick } = props;
  const { t } = useTranslation();
  const { path, entries, isLoading, error, open } = useSharePointBrowse(workspaceSlug, projectId, issueId);
  return (
    <div className="flex flex-col gap-2">
      <Crumbs path={path} rootName={libraryName} onOpen={open} />
      <div className="max-h-72 overflow-y-auto rounded-md border border-subtle">
        {isLoading && <p className="p-3 text-13 text-secondary">{t("sharepoint_attachments.loading")}</p>}
        {!isLoading && error && (
          <p role="alert" className="p-3 text-13 text-danger-primary">
            {error}
          </p>
        )}
        {!isLoading && !error && entries.length === 0 && (
          <p className="p-3 text-13 text-secondary">{t("sharepoint_attachments.empty_folder")}</p>
        )}
        {!isLoading && !error && entries.length > 0 && (
          <ul className="divide-y divide-subtle">
            {entries.map((entry) => (
              <EntryRow
                key={entry.path}
                entry={entry}
                disabled={isLinking}
                onOpen={() => open(entry.path)}
                onPick={() => onPick(entry)}
              />
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
