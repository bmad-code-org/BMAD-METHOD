# BMAD-METHOD

Open source framework for structured, agent-assisted software delivery. Skills live in `skills/`, with their script tests in `tests/` and their evals in `evals/`, each in a folder mirroring the skill's path under `skills/`. Python tooling is in `tools/`, the Astro docs site in `docs-site/`, and documentation in `docs/`. Edit skill source in `skills/` — never the dogfooded installs in `.agents/`, `.claude/`, or `_bmad/` (refreshed via `tools/dogfood.py`).

## Policy

- Use Conventional Commits for every commit.
- No tool or model attribution, anywhere.
- Push only when explicitly requested. Commit first; the worktree must be clean with no untracked files.
- Never bypass pre-commit hooks with `--no-verify`.
- Pull requests: branch from and target `dev` branch. Verify with `gh pr view` after creating.
- For GitHub release notes, follow [the two editorial reviews](tools/release.md#release-notes). Pause for feedback on the headline and highlights before drafting, then for approval of the finished copy.
- Never push to `main` except by following `tools/release.md`. Legacy npm installer is maintained separately on `V6.12` branch.
- Any agent hooks added to this repo must support all four platforms (Claude Code, Antigravity, Codex, Cursor) via shared scripts in `tools/hooks/` (synced via `uv run --no-cache --no-project tools/hooks/sync_hooks.py --write`).

## Where things are

- Rules shared by every skill that reads or writes the ticket tree: `tools/ticket-tree-rules.md`.
- Documentation conventions: `docs/_STYLE_GUIDE.md`.

## Running and verifying

- After editing code or skills — and before reporting work done, committing, or opening a PR — run `uv run --frozen tools/quality.py` and fix anything it reports (pre-commit linters, strict validators, `pytest`, help freshness, and `docs-site` checks).
- For faster iteration while editing: `uv run tools/validate_skills.py --strict` and `uv run --frozen python -B -m pytest`.
- `tools/quality.py` does not run per-skill structural pre-pass; run `uv run skills/toolsmith/bmad-toolsmith/scripts/prepass.py <skill-dir>` on every edited skill directory.

## Conventions that differ from defaults

- Skills, workflows, tasks, and agent definitions are prompt text an agent reads in full on every run. Length and ambiguity are paid on every run; a corner case is paid only when it occurs. So do not add instructions for exotic cases — the model usually handles them from context, and the reviewing human can correct it when it does not.
- Write template conditionals as block-level `{% if %}` on their own lines, never inside a sentence; a whitespace-only difference in one rendered variant is an acceptable price for readable source.
- Leave runtime choices as prose: when the model decides a value while running, the alternatives stay in the text. Render-time conditionals are only for values fixed before the render.
- Prefer deleting an instruction to hedging it.
- Automated tests assert outcomes produced by deterministic code. Do not write automated tests for LLM output or static skill prompt prose; deterministic template-rendering tests (`tests/**/test_render_*.py`) may assert `render_skill.py` outcomes (rendered paths, `{% if %}` branch inclusion/exclusion, injected config values, and `halt()` errors), and repo-wide structural and hygiene invariants live in `tools/tests/`.
- `skills/core-tools/` must stay 100% module-agnostic (no `method` ticket-tree, PRD/epic, or module-specific concepts).
- When changing skill behavior, CLI flags, or config options, update the matching `docs/` pages and module `help/` files.
- Shipped scripts under `skills/**/scripts/` run standalone via `uv run` with PEP 723 inline metadata (`requires-python = ">=3.11"`) and exit non-zero on failure.
- For repo tooling under `tools/`, prefer Python stdlib capabilities or well-tested libraries in `pyproject.toml` over hand-rolled parsers (strict minimal-dependency scrutiny applies to shipped scripts under `skills/`).
- Read and write frontmatter in scripts through `frontmatter.py` (`skills/core-tools/bmad/scripts/frontmatter.py`, vendored byte-for-byte into a skill's `scripts/frontmatter.py` via `skills/toolsmith/bmad-toolsmith/shapes/memory-agent/assets/frontmatter-template.py`). Do not write YAML parsers by hand.

## Skill authoring

- Before editing any skill, agent, template, reference, or module `help/` file under `skills/`, read `tools/skill-authoring.md` and follow its `Read before editing` sources (`canon.md`, `standards.md`) and six-lens pre-PR check (leanness, progressive disclosure, boundary hygiene).
- After authoring or making substantive changes to a skill's prompts or triggers, inspect `evals/<module>/<skill>/` and explicitly propose creating, expanding, or running evals (trigger tests at a minimum, via `bmad-eval` against multiple models) before considering the change done.
