# Lens: structure

Lane: disclosure, `bmad-facilitate` delegation, BMad wiring, and memory-agent invariants against `canon.md` and `lenses/standards.md`.

Read pre-pass JSON, `canon.md`, `lenses/standards.md`, and all prompt and model-read assets. Cite pre-pass fields directly; shape rules cover shipped templates (Jinja and `{placeholder}` tokens inside starter templates are expected). Return `modes/review.md` JSON (`id` prefix `structure-`).

## Disclosure and layout

- **Entry & layering:** branch-only prose in `SKILL.md` (`skill_md_tokens`, `files[].tokens` are evidence, not thresholds) high if a large share, else medium; reference smaller than pointer low (inline); reference depending on another or "as described above" high (sequential hand-offs allowed); 1-line/single-branch router medium; pre-loaded unreached routes high if often unreached, else medium.
- **Read cues:** pointers to skill files using casual "see"/"check" wording or omitting an explicit full-file read instruction (such as "load and read <file> in full") — medium (high on nested hops or gating steps).
- **Paths & patterns:** valid `path_findings` high (critical if activation depends on them); over-applied patterns medium (parallel reviewers on 1-file edit, state files on 1-shot task, menus on 1-job skill, missing multi-turn state, decision log duplicating live draft).

## Templates and memory agents

- **Templates:** missing `bmad-facilitate` in `required_skills` or self-writing a template doc (high); hand-coaching instead of a template, wrong folder, or missing `agents:` frontmatter (medium).
- **Memory agents (`_bmad/memory` or sanctum scripts):** missing `{target}/assets/` seed or `{target}/scripts/` (`wake.py`, `init-sanctum.py`, `frontmatter.py`) (critical); sanctum rule violations or token pruning caps (high); manual memory index/counts duplicating `wake.py` or `[agent]` duplicating sanctum persona (medium).

## Manifest, help, customization, and agents

- **Manifest & help:** `toml_errors` high (infer shape if `shape_hint` is `unknown`); `bmod_kind` `invalid` critical, `none` critical/medium when using `customize.toml` or `_bmad/scripts` without choosing an unregistered skill; `help_findings` or duplicated routing descriptions medium; install mechanics or `bmod.toml` details in help low.
- **Pre-pass `customize_findings`:** `entry-without-id` and `mixed-id-keys` medium; `boolean-toggle` medium (1) or high (3+); all others high.
- **Customization judgment:** hardcoded overridable paths/hooks (low; medium at 2+); missing `bmad-customize` pointer (low); unexecuted `resolve_customization.py`, legacy/non-resolver config reads, or unauthorized `_bmad/custom/` writes (`custom-io`) (high). Binary `[workflow]` switches (`interactive`, `orchestrator`) and array-of-tables attributes (`private = true`) are valid, not toggles.
- **Agents (`[agent]`):** missing menu/route targets (high); 1-line capability files (low); overlapping capabilities or unbacked persona promises (medium).

Not flagged: thin memory-agent `SKILL.md`, full identity load on waking, small uncarved branches, omitting `customize.toml` when unused, empty `persistent_facts`, fixed `name`/`title`, or `lenses/lens-craft.md` issues.
