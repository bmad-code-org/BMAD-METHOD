# Skill Authoring Bar

Every PR that adds or edits a skill, agent, template, or module `help/` file must meet this bar. This page is the contributor entry point and pre-PR checklist; authoritative rules live in their single sources of truth below and are not restated here.

## Read before editing

- **Always load first:** `skills/toolsmith/bmad-toolsmith/canon.md` (prompt-quality canon and its ten tests) and `skills/toolsmith/bmad-toolsmith/lenses/standards.md` (skill contract: frontmatter, layout, paths, `customize.toml`, `bmod.toml`, help files, scripts).
- **Load on demand:**
  - Deep review rubrics: `skills/toolsmith/bmad-toolsmith/lenses/` (`lens-cold-consumer.md`, `lens-craft.md`, `lens-structure.md`, `lens-scripts-tests.md`, `lens-ecosystem-evals.md`, `review-triage.md`).
  - New skill shapes, rendered agents, or `bmad-facilitate` templates: `skills/toolsmith/bmad-toolsmith/shapes/`.
  - Ticket-tree skills: `tools/ticket-tree-rules.md`.
  - Rendered-skill Jinja token syntax (`Token Forms` / `Templates in Rendered Skills`) or looking up a failing `validate_skills.py` rule ID: `tools/skill-validator.md`.

## Core-vs-module boundary hygiene

`skills/core-tools/` is 100% module-agnostic. Core skills (`bmad`, `bmad-facilitate`, `bmad-review`, `bmad-distill`, and siblings), their references, scripts, and rubrics carry no `method` concepts — no ticket-tree rules, PRD/epic/initiative workflows, or module-specific agent names.

Domain guidance, document templates, and review rubrics belong in the module that owns them (`skills/method/bmod-method/`, `skills/founder/`, and so on), discovered through `bmod.toml` and module libraries rather than hardcoded in core-tools.

## Trust the model — do not over-explain

State the goal and consumer in 1–2 lines and let a capable LLM choose how to converse, phrase, and adapt. Keep extra prose only for non-inferable contracts: exact script commands, file/frontmatter schemas, hard ordering gates, or a named failure the model hits without it.

Write for a stateless reader seeing only the current file: never transcribe ticket rationale or change history ("replaces X", "no longer Y", "supersedes older Z"), and fix stale sibling docs in place instead of adding override caveats. Never bolt edge-case clauses onto an existing paragraph — split or rewrite instead, and treat `long_paragraphs` hits from `prepass.py` as a smell to cut or break up.

## Six-lens pre-PR smell check

Audit every edited prompt file — entry, references, routes, help files, and model-read templates — against these six lenses:

1. **Leanness** (`canon.md`, `lens-craft.md`): every passage passes canon tests 1–10 — Core Test, one sentence first, one topic per paragraph, *why* over ALL-CAPS commands, and plain literal mechanisms.
2. **Progressive disclosure** (`canon.md` test 6, `standards.md`, `lens-structure.md`): branch-only procedures live in flat, standalone `references/` files loaded on demand, one level deep.
3. **Contradiction and single-source sweep**: each rule or menu entry lives once across sibling templates, agent `SKILL.md`/`workflow.md`, and module `help/routing.toml` + `help/*.md`.
4. **Prose, shell, and scripts** (`canon.md`, `standards.md`, `lens-craft.md`): follow the three-rung ladder (goal prose → inline shell → earned PEP 723 script); no thin CLI wrappers or brittle regexes over prose.
5. **Customization** (`standards.md`, `lens-structure.md`): every `customize.toml` key is read in the skill body; avoid boolean feature flags (binary `[workflow]` switches and array-of-tables attributes stay allowed).
6. **Triggers** (`canon.md`, `lens-craft.md`): two-part `description` (one concise third-person sentence + `Use when ...`), at most 1024 characters, with no "when to use" text repeated in the body.

## Mandatory verification

Run these checks on every skill PR (plus `uv run --frozen tools/quality.py` on `HEAD` before pushing):

```bash
uv run skills/toolsmith/bmad-toolsmith/scripts/prepass.py <skill-dir>
uv run tools/validate_skills.py --strict
uv run tools/validate_file_refs.py --strict
uv run skills/core-tools/bmad/scripts/validate_manifests.py
uv run --frozen python -B -m pytest
```

Inspect `prepass.py` JSON output for `frontmatter_ok`, `description_chars`, `path_findings`, `script_findings`, `customize_findings`, `help_findings`, `toml_errors`, `long_paragraphs`, and `repeated_passages` before considering the skill ready.
