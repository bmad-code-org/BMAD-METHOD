---
title: "Document Facilitation and Templates"
when: "Facilitation modes, extends:, companions:, lint:"
tags: [facilitate, templates, extends, companions, lint, html, modes, freeform, headless]
related: [bmad-customize/customization, core-tools/team-adoption]
---

# Facilitated Documents from Templates

`bmad-facilitate` coaches a user through any structured document from a template, and updates or validates existing documents. Any installed module can ship templates in `doc-templates/`, and projects/users can add or extend templates without editing shipped files.

## Listing available templates

Never guess or answer template availability from memory: run `uv run "{project-root}/_bmad/scripts/knowledge.py" --templates --project-root "{project-root}" --root "<skills-root>"` (or `uv run "{project-root}/_bmad/scripts/list_templates.py" --project-root "{project-root}" --libraries-of "<skill-root>" --root "<skills-root>" --brief` when external URLs or custom `template_libraries` are configured).

## Modes and pacing

| Mode / Setting | Behavior |
|---|---|
| `freeform` (default) | Works conversationally across sections in any order, updating `{doc}` quietly and playing back settled decisions. |
| `step-by-step` | Walks sections sequentially with a progress counter (`<title> · <section> (i of N)`). Required when `order: fixed` is set unless `fast` is chosen. |
| `fast` | Folds opening questions into one batch, drafts remaining sections tagged `[ASSUMPTION]`, and walks assumptions with the user. |
| `headless` / autonomous | Skips interactive questions when explicitly requested or handed complete inputs, tagging inferred gaps `[ASSUMPTION]` and emitting JSON at close. |

- Every section in the template is settled before Finalize (`required`, `optional`, or `include when` checked against its condition).
- Unfinished runs resume cleanly in a fresh chat directly from the document file.
- If no template fits, `bmad-facilitate` builds a fitting structure and offers to save it with `document-template` at Close.

## Extending and customizing templates

- **Extend without copying (`extends: <id>`):** Place a file in `_bmad/custom/facilitate-templates/` with `extends: <id>` in frontmatter (or add a gitignored folder inside `{project-root}` to `workflow.template_libraries` in `_bmad/custom/bmad-facilitate.user.toml`, resolved by `list_templates.py`). Added sections go where their comments specify, and upstream template updates still apply.
- **Replace a template:** Copy it into `_bmad/custom/facilitate-templates/` keeping its `template: <id>` (project copies shadow module templates).
- **Shared template libraries:** Add local paths or pinned GitHub URLs to `workflow.template_libraries` via `bmad-customize`.
- **Template hooks:** Templates support `guidance:`, `rubric:`, `companions:`, `forbid_id_prefixes:`, `lint:` (script or command run at Finalize), `view:` (`offer|always|never`), and `style:`.

## HTML views and Close

- `bmad-facilitate.toml` sets `visuals`, `style`, and `view` (`never` disables HTML globally).
- `modules.core-tools.design_system` (set in `bmad setup`) steers HTML artifacts across modules unless a template's own `layout` defines a bespoke aesthetic.
- At Close, interactive runs invoke a fresh-context `bmad` lookup returning 1 primary next step, 0–2 installed alternatives, and a fresh-chat/compact reminder.
