/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

type TTranslate = (key: string, params?: Record<string, unknown>) => string;

// Codes of the approval endpoints (plane/utils/approval) and of the document upload (plane/utils/document_store) that
// have a translated sentence each; the keys are under `approval.errors`. Any other code shows the server's own
// sentence, and when there is none, the fallback.
const TRANSLATED_CODES = new Set([
  "not_an_approval",
  "forbidden",
  "not_found",
  "not_allowed",
  "not_approver",
  "step_not_available",
  "review_blocked",
  "not_latest_version",
  "no_version",
  "comment_required",
  "comment_too_long",
  "empty_workflow",
  "duplicate_step",
  "invalid_unlock_mode",
  "missing_dependency",
  "self_dependency",
  "cycle",
  "invalid_approver",
  "approver_required",
  "name_required",
  "name_too_long",
  "too_many_steps",
  "invalid_due_date",
  "other_work_item",
  "other_document",
  "state_group_missing",
  // delegating a step (C8a)
  "delegate_not_allowed",
  "no_department",
  "other_department",
  "step_decided",
  "same_approver",
  // withdrawing a version and answering corrections (C8b)
  "version_decided",
  "request_not_current",
  "explanation_required",
  "answer_too_long",
  // removing the file of a version (C8d)
  "file_removed",
  "reason_required",
  "reason_too_long",
  // uploading a version
  "invalid_type",
  "invalid_size",
  "file_too_large",
  "type_changed",
  "changed_externally",
  "name_taken",
  "upload_incomplete",
  "size_mismatch",
  "upload_expired",
  "not_configured",
  "throttled",
  "upload_unsupported",
  "upload_failed",
]);

// Codes whose sentence lives elsewhere: a project that lets only assignees change a work item
const OTHER_CODE_KEYS: Record<string, string> = {
  work_item_edit_restricted: "issue.edit_restricted",
};

const readText = (value: unknown): string | undefined =>
  typeof value === "string" && value.trim() ? value : undefined;

/**
 * One sentence for an error of the acceptance endpoints or of uploading a version, in the person's language where the
 * error code is known, else the server's own sentence, else `fallback`.
 */
export const getApprovalErrorMessage = (error: unknown, fallback: string, t: TTranslate): string => {
  if (!error || typeof error !== "object") return readText(error) ?? fallback;
  const payload = error as Record<string, unknown>;
  const code = readText(payload.error_code);
  if (code) {
    const key = OTHER_CODE_KEYS[code] ?? (TRANSLATED_CODES.has(code) ? `approval.errors.${code}` : undefined);
    if (key) {
      const message = t(key);
      // the translation store echoes the key back when it has no entry
      if (message !== key) return message;
    }
  }
  return readText(payload.error) ?? readText(payload.detail) ?? readText(payload.message) ?? fallback;
};
