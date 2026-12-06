/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import { observer } from "mobx-react";
import { Button } from "@makeplane/propel/components/button";
import { Select } from "@plane/blocks/select";
import { setToast } from "@plane/blocks/toast";
import { EUserPermissions, EUserPermissionsLevel } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import type { TLiteBoardIssue, TPartialProject } from "@plane/types";
import { getLiteErrorMessage } from "@/helpers/lite";
import { LITE_BOARD_OPEN_GROUPS } from "@/helpers/lite-board";
import { LITE_TOUCH_BUTTONS_CLASS, LITE_TOUCH_CLASS, LITE_TOUCH_FIELD_CLASS } from "@/helpers/lite-mobile";
import { useLite } from "@/hooks/store/use-lite";
import { useProject } from "@/hooks/store/use-project";
import { useUser, useUserPermissions } from "@/hooks/store/user";

type Props = {
  workspaceSlug: string;
  today: string;
  /** Due date, `YYYY-MM-DD` or "" for none; the calendar strip sets it too */
  dueDate: string;
  onDueDateChange: (date: string) => void;
};

const NO_AFTER = "";

/**
 * Quick add: name, project, due date and "after task". The new work item is assigned to the person; "after task"
 * gives it a "blocked by" relation to the chosen work item, and nothing else (no lag, no other relation types).
 */
export const LiteQuickAdd = observer(function LiteQuickAdd(props: Props) {
  const { workspaceSlug, today, dueDate, onDueDateChange } = props;
  const { t } = useTranslation();
  const { data: currentUser } = useUser();
  const { allowPermissions } = useUserPermissions();
  const { joinedProjectIds, getPartialProjectById } = useProject();
  const { boardIssues, quickAdd } = useLite();
  const [name, setName] = useState("");
  const [projectId, setProjectId] = useState<string | undefined>(undefined);
  const [afterIssueId, setAfterIssueId] = useState<string>(NO_AFTER);
  const [isSubmitting, setIsSubmitting] = useState(false);

  // projects where the person may create work items
  const projects = joinedProjectIds
    .filter((id) =>
      allowPermissions(
        [EUserPermissions.ADMIN, EUserPermissions.MEMBER],
        EUserPermissionsLevel.PROJECT,
        workspaceSlug,
        id
      )
    )
    .map((id) => getPartialProjectById(id))
    .filter((project): project is TPartialProject => !!project);
  const selectedProject = projects.find((project) => project.id === projectId) ?? projects[0];

  const afterOptions: (TLiteBoardIssue | { id: typeof NO_AFTER })[] = [
    { id: NO_AFTER },
    ...(boardIssues ?? []).filter((issue) => issue.state__group && LITE_BOARD_OPEN_GROUPS.includes(issue.state__group)),
  ];
  const afterLabel = (option: TLiteBoardIssue | { id: string }) =>
    "name" in option
      ? `${getPartialProjectById(option.project_id)?.identifier ?? ""}-${option.sequence_id} ${option.name}`
      : t("lite.quick_add.after_none");
  const selectedAfter = afterOptions.find((option) => option.id === afterIssueId) ?? afterOptions[0];

  if (projects.length === 0) return <p className="text-13 text-tertiary">{t("lite.quick_add.no_projects")}</p>;

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!name.trim() || !selectedProject || !currentUser?.id || isSubmitting) return;
    setIsSubmitting(true);
    try {
      const result = await quickAdd(
        workspaceSlug,
        currentUser.id,
        {
          name,
          project_id: selectedProject.id,
          target_date: dueDate || null,
          after_issue_id: afterIssueId || null,
        },
        today
      );
      setToast(
        result.relationFailed
          ? { type: "warning", title: t("lite.quick_add.created"), message: t("lite.quick_add.relation_failed") }
          : { type: "success", title: t("toast.success"), message: t("lite.quick_add.created") }
      );
      setName("");
      setAfterIssueId(NO_AFTER);
    } catch (error) {
      setToast({
        type: "error",
        title: t("toast.error"),
        message: getLiteErrorMessage(error, t("lite.quick_add.error")),
      });
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <form
      onSubmit={(event) => void submit(event)}
      aria-label={t("lite.quick_add.title")}
      className="flex flex-col gap-3 rounded-lg border border-subtle bg-layer-1 p-2 md:flex-row md:flex-wrap md:items-end md:gap-2"
    >
      <label className="flex flex-col gap-1 text-12 text-tertiary md:min-w-48 md:flex-[2_1_14rem]">
        {t("lite.quick_add.name")}
        <input
          value={name}
          onChange={(event) => setName(event.target.value)}
          placeholder={t("lite.quick_add.name_placeholder")}
          maxLength={255}
          required
          className={cn(
            "h-8 min-w-0 rounded-md border border-subtle bg-surface-1 px-2 text-13 text-primary placeholder:text-placeholder focus:border-accent-strong focus:outline-none",
            LITE_TOUCH_FIELD_CLASS
          )}
        />
      </label>
      <div className="flex min-w-0 flex-col gap-1 text-12 text-tertiary md:min-w-36 md:flex-[1_1_10rem]">
        <span>{t("lite.quick_add.project")}</span>
        <Select<TPartialProject>
          getValues={() => projects}
          value={selectedProject ?? null}
          onChange={(next) => setProjectId(String(next))}
          getOptionValue={(project) => project.id}
          getOptionLabel={(project) => project.name}
          getOptionSearchText={(project) => `${project.identifier} ${project.name}`}
          pinSelected={false}
          contentSizing="anchor"
        >
          <Select.Trigger<TPartialProject> variant="select-lg" className={cn("w-full", LITE_TOUCH_CLASS)}>
            {(options) => <span className="min-w-0 grow truncate text-left">{options[0]?.name}</span>}
          </Select.Trigger>
        </Select>
      </div>
      <label className="flex flex-col gap-1 text-12 text-tertiary md:flex-[0_1_9rem]">
        {t("lite.quick_add.due_date")}
        <input
          type="date"
          value={dueDate}
          onChange={(event) => onDueDateChange(event.target.value)}
          className={cn(
            "h-8 min-w-0 rounded-md border border-subtle bg-surface-1 px-2 text-13 text-primary focus:border-accent-strong focus:outline-none",
            LITE_TOUCH_FIELD_CLASS
          )}
        />
      </label>
      <div className="flex min-w-0 flex-col gap-1 text-12 text-tertiary md:min-w-40 md:flex-[2_1_12rem]">
        <span>{t("lite.quick_add.after")}</span>
        <Select<TLiteBoardIssue | { id: string }>
          getValues={() => afterOptions}
          value={selectedAfter}
          onChange={(next) => setAfterIssueId(String(next ?? NO_AFTER))}
          getOptionValue={(option) => option.id}
          getOptionLabel={afterLabel}
          pinSelected={false}
          contentSizing="anchor"
        >
          <Select.Trigger<TLiteBoardIssue | { id: string }>
            variant="select-lg"
            className={cn("w-full", LITE_TOUCH_CLASS)}
          >
            {(options) => (
              <span className="min-w-0 grow truncate text-left">{options[0] ? afterLabel(options[0]) : null}</span>
            )}
          </Select.Trigger>
        </Select>
      </div>
      <div className={cn("flex", LITE_TOUCH_BUTTONS_CLASS, "max-md:[&_button]:w-full")}>
        <Button
          type="submit"
          variant="primary"
          size="lg"
          stretch="auto"
          label={t("lite.quick_add.submit")}
          disabled={!name.trim() || isSubmitting}
        />
      </div>
    </form>
  );
});
