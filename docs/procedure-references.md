<!--
Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
SPDX-License-Identifier: AGPL-3.0-only
See the LICENSE file for details.
-->

# Procedure references

A project that follows a written procedure can record which version of the procedure it follows, and each work item can say which step of the procedure it carries out and on which form. Example: work item "Approve the label artwork", procedure step `4.2.3`, form `F-12`.

## Turning it on

**Project settings → Features → Procedure references.** Project admins can use the switch. It only appears in projects that use work item types.

The project needs a **default work item type** before the switch can be turned on, because the feature adds its properties to that type. Without one, the switch is off and the description says what is missing. The server refuses the same request with `400` and `PROCEDURE_REFERENCES_NEED_DEFAULT_TYPE`. Turning the switch off is always possible.

Turning it on adds two **text properties** to the default type:

| Key             | English title  | What it holds                                          |
| --------------- | -------------- | ------------------------------------------------------ |
| `procedure_ref` | Procedure step | the point of the procedure, such as `4.2.3`            |
| `form_ref`      | Form           | the form or system the step is done in, such as `F-12` |

They are ordinary custom properties. People fill them in on the work item (sidebar, create form). Admins can rename them, and the feature still finds them by their read-only `key`. A type is shared by every project of the workspace that links it, so the two properties also show in those other projects. The chip and the filters only appear in projects that have the switch on.

If the type already has a text property with one of the feature's titles (in any language) and no key, that property is **adopted**: it gets the key, and the values people already typed in count. A property that was switched off is switched back on. Turning the feature off does not remove the properties or their values; turning it on again picks them up.

### The language of the titles

The titles are written **once, in the interface language of the person who turns the switch on** (from their profile). Languages without their own titles get English; `pl-x-podlaski` gets Polish. Property titles are stored data that everyone in the workspace sees, not interface strings that follow each viewer's language. The type catalogue does the same (see `docs/work-item-types.md`). The labels of the filters and of the chip's tooltip are interface strings. They follow the viewer's language and do not change when an admin renames a property.

## The procedure of the project

While the switch is on, the Features page also shows two project fields, saved together:

- **Procedure version** (`procedure_version`): free text, up to 64 characters, such as `8`.
- **Link to the procedure document** (`procedure_url`): up to 2048 characters. Only **http and https** addresses with a host are accepted. The server refuses anything else, and the form says so before saving. This stops `javascript:` or `file:` links from being saved and later opened from the header.

Both are optional. The project header shows a badge "Procedure 8" (or "Procedure" when there is only a link). When there is a link, the badge opens it in a new tab. Nothing is shown while the switch is off or both fields are empty.

## In lists and on the timeline

List rows and timeline rows show the work item's **form** as a small chip after its name. The chip's tooltip names the form and the procedure step. The web app loads the references of a project with one request (`GET /api/workspaces/<slug>/projects/<id>/procedure-references/`, answering `{"enabled": bool, "references": {work item id: {"procedure_ref", "form_ref"}}}`). It fetches them again after a property value is saved from the work item sidebar or the create form.

## Filters

The work item filters of a project with the switch on offer **Procedure step** and **Form**. Each one lists the values that occur in the project's work items, in natural order (`4.2.9` before `4.2.10`). A filter with no values is not offered. Values are compared as trimmed text. The API takes `procedure_ref`, `procedure_ref__in`, `form_ref` and `form_ref__in`.

**"Not" is not offered** for these filters, because the API cannot negate them yet. A negated condition would be sent and ignored, and the list would show work items the person meant to exclude.

## Duplicating a project

A copy takes the switch, the procedure version and the link (see `docs/duplicating-projects.md`). The copy links the same work item types, so the properties are already there. When work items are copied with custom property values (the default), their procedure step and form come along.

## For developers

- Server: `apps/api/plane/utils/procedure_references.py` (seeding, titles per language, reading the references, the filter `Q`, cleaning the URL and version). `IssueTypeProperty.key` and the project fields come from migration `0173_project_procedure_reference`. The switch is handled in `ProjectSerializer` (`apps/api/plane/app/serializers/project.py`), the endpoint is in `apps/api/plane/app/views/issue/property_value.py`, and the filters are in `apps/api/plane/utils/filters/filterset.py`.
- Web: types in `packages/types/src/procedure-reference.ts`; helpers (`isValidProcedureUrl`, `getSafeProcedureUrl`, `getProcedureReferenceValues`) in `packages/utils/src/procedure-reference.ts`; the filter config in `packages/utils/src/work-item-filters/configs/filters/procedure-reference.ts`; the data hook in `apps/web/hooks/use-procedure-references.ts`; components in `apps/web/components/issues/procedure-reference/` and `apps/web/components/settings/project/content/procedure-references-control.tsx`.
