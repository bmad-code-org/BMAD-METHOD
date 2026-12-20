# Lens: structure

Lane: disclosure, `bmad-facilitate` delegation, BMad wiring, rendered variants, and memory-agent invariants against `canon.md` and `lenses/standards.md`.

Load and read in full: pre-pass JSON, `canon.md`, `lenses/standards.md`, every `entry`, `prompt`, and model-read asset in `files[]`, plus `customize.toml`, `bmod.toml`, `help/routing.toml`, `roster.toml` and files in `doc-templates/` wherever present in the skill or record. Cite pre-pass fields directly and apply shape rules to shipped templates (Jinja and `{placeholder}` tokens inside starter templates are expected), using `lens: "structure"` and `id` prefix `structure-` in the `modes/review.md` return contract.

## Disclosure and layout

- **Entry and layering:** flag branch-only prose inlined in `SKILL.md` (`skill_md_tokens` and `files[].tokens` are evidence, not thresholds), references smaller than their pointer (inline them), nested multi-hop reference folders or chains, cross-file context coupling ("as described above" / "previous phases above", sequential hand-offs allowed), 1-line/single-branch routers, and pre-loaded unreached routes.
- **Read cues:** flag pointers to skill files using casual "see" or "check" wording or omitting an explicit full-file read instruction (such as "load and read `<file>` in full").
- **Paths and patterns:** flag valid `path_findings` (including live legacy manifest or config reads) and over-applied patterns (parallel reviewers on 1-file edits, state files on 1-shot tasks, menus on 1-job skills, missing multi-turn state, or decision logs duplicating live drafts).
- **Rendered selector variants (when rendered):** inspect `render_skill.py` errors or selector outputs across every allowed selector value for contradictory branches, dropped required conventions, or broken Jinja blocks.

## Templates and memory agents

- **Templates:** flag missing `bmad-facilitate` in `required_skills`, agents self-writing a template document instead of delegating, hand-coaching instead of using a template, wrong template folder, or missing `agents:` frontmatter.
- **Memory agents (`_bmad/memory` or sanctum scripts):** flag missing `{target}/assets/` seed files or `{target}/scripts/` (`wake.py`, `init-sanctum.py`, `frontmatter.py`), sanctum rule violations or token pruning caps, manual memory indexes duplicating `wake.py`, or `[agent]` fields duplicating sanctum persona.

## Manifest, help, customization, and agents

- **Manifest and help:** flag `toml_errors` (infer shape if `shape_hint` is `unknown`), invalid `bmod_kind` (or `none` when using `customize.toml` or `_bmad/scripts` without choosing an unregistered skill), `help_findings`, duplicated routing descriptions, and install mechanics or `bmod.toml` key details in help files.
- **Customization:** cite every pre-pass `customize_findings` entry (`persona-in-workflow`, `boolean-toggle`, `unread-key`, `unknown-token`, `missing-resolver-call`, `entry-without-id`, `mixed-id-keys`, `jinja-without-renderer`, `template-has-runtime-vars`, `agent-missing-field`, `menu-item-target`, `unknown-agent-key`). Also flag hardcoded overridable paths/hooks, missing `bmad-customize` pointers for user-changeable keys, legacy config reads, or unauthorized `_bmad/custom/` writes (`custom-io`). Binary `[workflow]` switches (`interactive`, `orchestrator`, `dry_run`) and array-of-tables attributes (`private = true`) are valid, not toggles.
- **Agents (`[agent]`):** flag missing menu or route targets, 1-line capability files, overlapping capabilities, or unbacked persona promises.

Not flagged: thin memory-agent `SKILL.md`, full identity load on waking, small uncarved branches, omitting `customize.toml` when unused, empty `persistent_facts`, fixed `name`/`title`, or `lenses/lens-craft.md` issues.
