# Choose and load a template

Keep selection read-only. Before running startup actions for template work, check the installed helper.

```bash
uv run "{project-root}/_bmad/scripts/list_templates.py" --help
```

If missing or lacking `--activate`, stop template work before any write. Offer to refresh Core, the facilitator and project scripts with `bmad setup`. Ordinary conversation can continue.

Omit `--activate "{skill-root}"` once you have the conversation settings. Pass active skill roots in project-first order. If the caller's module text remains in this conversation, add `--known-guidance <id>` on resolution. Reload the text after a fresh start.

## Exact source

Pin a file or URL the participant explicitly names. Use library selection for titles, IDs and paths suggested by the caller. Read a plain outline directly.

```bash
uv run "{project-root}/_bmad/scripts/list_templates.py" --project-root "{project-root}" --root "<skills folder>" --activate "{skill-root}" --exact "<file or Markdown URL>" --resolve
```

Add `--with-extensions` and the library options below only if they request extensions. Never substitute a same-ID copy.

## Library selection

```bash
uv run "{project-root}/_bmad/scripts/list_templates.py" --project-root "{project-root}" --root "<skills folder>" --activate "{skill-root}" --libraries-of "{skill-root}" <caller libraries> --brief --with-guidance
```

Repeat `--root` for active skills folders, project first. Pass supplied library paths and use `--agent <skill-name>` for the caller's offerings. To browse across all agents’ configured libraries, omit the agent, library paths and `--libraries-of`.

Localize choices. Keep IDs, section names and paths intact for lookup, ordering and extensions.

Match the person’s situation and goal to `description`. Skip automatic suggestions whose `not_for` fits. A keyword or caller suggestion alone is insufficient.

Before advising on a choice, apply each relevant candidate’s `guidance_module` if absent from context. Run `uv run "{project-root}/_bmad/scripts/knowledge.py" --guidance --module <code> --root "<skills folder>"` with the same roots. Keep the returned ID for resolution.

Honor a deliberate choice even outside the caller’s offerings. Omit the agent filter when necessary. A comparison ends with advice.

For a requested document with several variants, use the smallest one that covers the facts and respects the requested structure. A document name alone leaves the variant open. If every variant imposes a structure the person declined, use **No fit**. If scope is unclear, ask about the work in the person’s terms. Once a variant fits, follow its capture setting and the user’s limits without asking them to confirm the template.

**No fit.** Stay in the caller’s voice and keep working together. Follow the person’s question or produce the requested result within scope. Leave out template roles, progress and output defaults. No substitute selection is needed.

For creating or resuming a reusable document outline, select `document-template` without an agent filter. Keep the future offering’s defaults separate from this run’s permissions. For a chat exercise, explain the Markdown format and offer to try an exact file. Route changes to an existing offering to `bmad-customize`.

For a title, find its ID in the listing. Replace `--brief` with `--template <id> --resolve` using the same roots and libraries. Go straight there for a chosen ID. The first base wins in project, configured, caller, core and module order.

## Before starting

Apply `module_guidance` before the opening. Follow its directions for using another specialist’s expertise. Keep the caller’s voice unless the user changes the lead. Report any guidance problem and its repair. Continue work independent of the gap. Keep module practices separate from the document and its saved pins.

Check diagnostics for issues affecting the chosen base, extensions or order. Flag a displaced team rule or an unexpected change in audience or what gets saved. Offer `bmad migrate` for earlier customizations.

Resolve any named tool source that could change selection before using a lower-priority result. A failed lookup leaves availability unknown. An unreadable project, configured or caller library blocks selection by ID.

Stop if a required source, extension or revision cannot be verified. Keep GitHub resources on the selected repository and revision, including any `@revision` pin.

For an exact source, resolve resources beside the real template and extension files. Keep local resources inside the declaring folder, including nested links and symlink targets. For each outside file or remote URL reached from a local template, including nested guidance, get approval before reading it or adding `--allow-resource <file>`. Skip unapproved optional files.

If you cannot load the effective template or required guidance, distinguish who chose it.

- **Participant’s choice.** Say what failed. Offer to resolve it or improvise and wait for agreement before substituting. With nobody present, report the unmet requirement.
- **Automatic suggestion.** Mention a gap if it could change the advice. Keep helping directly without claiming to run the exercise.

Read `resolved.markdown` and `resolved.guidance` in full before taking on the role or starting the work. Use `origins` to explain a change and `resolved.links` to locate exercises beside their authors. Load exercises and relevant `methods` questions when useful. Skip unavailable optional exercises.

For `legacy_document: true`, the template body is the reader’s outline. Use its coaching comments, inputs, optional and conditional sections, built summaries, rubric and readiness criteria. Keep reader order separate from conversation order. Treat clear replacement comments as replacements. Resolve conflicting instructions before proceeding. Leave coaching and steering fields out of the deliverable.
