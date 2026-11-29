<!-- bmad:context -->
<!-- Verified 2026-10-04 against 3cae711e. Managed by bmad-project-context; edits inside this block are replaced on refresh. Keep anything you want preserved outside the markers. -->

# BMAD-METHOD

Open source framework for structured, agent-assisted software delivery. Skills live in `skills/`, with their script tests in `tests/` and their evals in `evals/`, each in a folder mirroring the skill's path under `skills/`. Python tooling is in `tools/`, the Astro docs site in `docs-site/`, and documentation in `docs/`.

## Policy

- Use Conventional Commits for every commit.
- No tool or model attribution, anywhere.
- Push only when explicitly requested. Commit first; the worktree must be clean with no untracked files.
- Pull requests: branch from and target `dev` branch. Verify with `gh pr view` after creating.
- Never push to `main` except by following `tools/release.md`. Legacy npm installer is maintained separately on `V6.12` branch.

## Where things are

- Skill validation rules: `tools/skill-validator.md`.
- Rules shared by every skill that reads or writes the ticket tree: `tools/ticket-tree-rules.md`.
- Documentation conventions: `docs/_STYLE_GUIDE.md`.

## Running and verifying

- To validate skills: `uv run tools/validate_skills.py --strict`.
- To run the Python tests: `uv run --frozen python -B -m pytest`.

## Conventions that differ from defaults

- Skills, workflows, tasks, and agent definitions are prompt text an agent reads in full on every run. Length and ambiguity are paid on every run; a corner case is paid only when it occurs. So do not add instructions for exotic cases — the model usually handles them from context, and the reviewing human can correct it when it does not.
- Write template conditionals as block-level `{% if %}` on their own lines, never inside a sentence; a whitespace-only difference in one rendered variant is an acceptable price for readable source.
- Leave runtime choices as prose: when the model decides a value while running, the alternatives stay in the text. Render-time conditionals are only for values fixed before the render.
- Prefer deleting an instruction to hedging it.
- Automated tests assert outcomes produced by deterministic code. Do not write automated tests for LLM output or for static source text.
- Read and write frontmatter in scripts through `frontmatter.py` (`skills/core-tools/bmad/scripts/frontmatter.py`, vendored byte-for-byte into a skill's `scripts/frontmatter.py` via `skills/toolsmith/bmad-toolsmith/shapes/memory-agent/assets/frontmatter-template.py`). Do not write YAML parsers by hand.

<!-- /bmad:context -->

## Skill authoring

- Before editing any skill, agent, template, reference, or module `help/` file under `skills/`, read `tools/skill-authoring.md` and follow its `Read before editing` sources (`canon.md`, `standards.md`) and six-lens pre-PR check (leanness, progressive disclosure, boundary hygiene).
- Run the structural pre-pass on every edited skill directory: `uv run skills/toolsmith/bmad-toolsmith/scripts/prepass.py <skill-dir>`.

## Manual cleanroom testing

- Reusable cleanroom fixtures live under `~/bmad-sandboxes/`: mono fixtures as orphan branches (`master` greenfield, `brownfield-clean`, `brownfield-messy`, `brownfield-monorepo`) in the Orca-registered `bmad-manual-test-cleanroom` repo, polyrepo fixtures under `~/bmad-sandboxes/poly-fixtures/` (`greenfield-poly`, `brownfield-poly`), and a launcher script `~/bmad-sandboxes/cleanroom.py`.
- When asked to spin up a manual cleanroom for work in the current worktree, run `uv run ~/bmad-sandboxes/cleanroom.py create --fixture <fixture> --from <source-worktree> --name <slug>` (defaulting `--fixture` to `greenfield-mono`), or create a child Orca worktree under `bmad-manual-test-cleanroom`, replace its `.agents/skills/` with a clean copy of `<source-worktree>/skills/*/*` (excluding `__pycache__`, `*.pyc`, and `.eval-results`), commit that copy so `git status` starts clean, leave `_bmad/` absent unless asked to pre-run setup, and report the path. Use `cleanroom.py refresh --target <path> --from <source-worktree>` to sync skill edits in place while iterating.
