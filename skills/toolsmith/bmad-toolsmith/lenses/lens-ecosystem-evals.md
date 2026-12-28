# Lens: ecosystem-and-evals

Lane: untouched related docs/help parity, sibling trigger collisions, module wiring, and eval-suite quality for `{target}` inside `{project-root}`.

Load and read `canon.md`, `lenses/standards.md`, pre-pass JSON, `{target}/SKILL.md`, `bmod.toml`, any existing `roster.toml`, `customize.toml`, and `{target}/help/` files in full, listing every inspected doc, sibling skill, module file, and eval file in `checked` (`lens: "ecosystem-and-evals"`, `id` prefix `eco-`). Zero quota: return `findings: []` if ecosystem and evals hold up.

## Related docs, help, and module parity

- Extract every public skill name, mode/code, CLI flag, config or `customize.toml` key, accepted enum value, output path, and core behavior from `{target}`.
- Search `docs/`, `README*`, sibling module `bmod-*/help/routing.toml`, `bmod-*/help/*.md`, `*/customize.toml`, and `doc-templates/` in `{project-root}` for `{target}`'s skill name and changed or key identifiers (even when one doc page was already updated).
- Flag stale pages, omitted options, broken cross-references, or statements contradicting live skill files, while ignoring unrelated pre-existing legacy drift elsewhere in the repo.
- Check core-vs-module boundary hygiene: `skills/core-tools/` must stay 100% module-agnostic with no `method` ticket-tree, PRD/epic, or module-specific concepts.

## Sibling trigger collisions and overlap

- Read the YAML frontmatter (`name` and `description`) of sibling skills in the same module and closely related skills in `{project-root}/skills/` (or `.agents/skills/`).
- Flag overlapping `Use when` phrases, missing `Not for <sibling>` disambiguation where realistic user requests could misroute between siblings, or duplicated capabilities across skills in the same module.

## Eval suite quality (when `evals_dir` exists)

Read any `cases.json`, `triggers.json`, `judge.md`, `gauntlet.json` and linked rubrics in `evals_dir` in full. Check that tests of adaptive interaction let the next user message depend on the reply.

- **Outcome vs. ritual rubrics:** flag rubric items asserting mechanical process checklists, internal phrasing, or word/line-count proxies instead of what the output's consumer actually needs.
- **Atomic checks:** flag compound multi-requirement rubric strings that should be split atomically, and machine-verifiable invariants (file existence, untouched fixtures, CLI exit codes, exact keys) left to LLM judging instead of direct checks.
- **Discrimination:** identify plausible bad results that pass and useful alternatives that fail. Recommend calibration where judgment is disputed. Question cases that protect only an obsolete implementation.
- **Discovery and use.** Check natural requests, sibling collisions and actual activation after installation. Look for a clean control, override precedence, upgrade behavior and a fresh-session task. Distinguish a missing case from a proven failure.
