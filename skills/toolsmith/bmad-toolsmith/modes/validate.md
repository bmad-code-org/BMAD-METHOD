# Validate

Report what would stop a skill or a module installing, loading or firing. This mode writes nothing. Bare paths resolve from `{skill-root}`.

## Target

A path to a skill, a module folder holding a record and its members, or a repository.

## Checks

Run `uv run "{skill-root}/scripts/check_skill.py" "<target>" --project-root "{project-root}"` — pass the target repo as `--project-root` when validating a repository outside `{project-root}`, add `--outside-bmad` for third-party source, even when its name starts with `bmad-` (rejects `bmad-` names and enforces module-code prefixes on members), and `--allow <rule>` only for skills that intentionally document a suppressed rule (such as `old-module-format`).

For a flat installed root use `--installed` without `--outside-bmad`. A partial module may have settings used only by absent members. Report those gaps separately from undeclared reads. To run trusted tests, repeat with `--run-tests` in a disposable copy with no live project state. Report unrun tests. A copy isolates file changes only.

When `legacy_module` is true, report the returned `message` in one line and stop. Otherwise judge the two non-deterministic rules:

- A record's `SKILL.md` body does anything other than redirect to `bmad setup <code>`.
- `help/routing.toml` or `help/*.md` tells the help agent things it cannot act on: install mechanics or manifest keys.

## Report

One line per finding: file, what is wrong, the fix (including any `bmod_validation` findings). Then print `counts` from `check_skill.py` (plus test results from `tests`), and separate source checks, installed discovery, setup and actual invocation. Claim only what ran. Offer to fix through `modes/edit.md`.

When `triggers.json` exists under a skill's `evals_dir` (from `check_skill.py`) or in an existing legacy `<skill.path>/evals/` folder, offer a trigger eval once and invoke the `bmad-eval` skill in trigger mode on a yes.
