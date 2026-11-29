---
id: epic-card-editor
type: epic
title: Inline Dispatch Card Editor
status: in-progress
refined: false
companions:
  - _bmad-output/initiative-fieldops/ux-system/DESIGN.md
  - _bmad-output/initiative-fieldops/ux-system/EXPERIENCE.md
---

# Epic 01: Inline Dispatch Card Editor

## Scope

Allow dispatchers to update job priority and assigned technician directly inside a dispatch board card without navigating to a full-page detail view.

## Requirements

- **E01-FR-01 (Inline priority and assignee edit):** Dispatchers can change a job card's priority (`Urgent`, `Standard`, `Flexible`) and assigned technician directly on the card in `Dispatch`.
- **E01-FR-02 (Optimistic save & concurrent edit conflict):** Changes save optimistically; if another dispatcher modified the same job since load (`409 Conflict`), show the latest server state, explain the conflict clearly, and let the user retry or revert cleanly without losing unsaved notes.
- **E01-FR-03 (Role-gated reassignment):** Users without the `dispatcher` or `admin` role (e.g., read-only `observer` CSRs) see current priority and assignee but cannot reassign jobs, with clear feedback explaining why editing is disabled.

## Done When

All three requirements work end-to-end across desktop and tablet viewports with conflict recovery and permission clarity verified.
