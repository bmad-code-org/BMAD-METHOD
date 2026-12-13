# Ship

Outcome: the skill at `{target}` has been through the lenses and improved from them, is valid, installable, measured for cost and offered a trigger eval, and the user knows where it is and what to do next.

`{target}` is the skill folder, or the module folder after package or migrate: then the per-skill checks and the cost run for each member, and the manifest check for the record. Bare paths resolve from `{skill-root}`.

`{reports_folder}` was set at activation; if this session no longer holds it, recover it via `SKILL.md` activation steps 1 and 5 (`resolve_customization.py --key workflow` and `resolve_config.py --key core.output_folder`). When the conversation no longer holds the execution plan, read it from `{reports_folder}/<name>-build/plan.md`.

Run `uv run "{skill-root}/scripts/prepass.py" "{target}"`, for a module on the record and on each member; the sections below read its JSON.

## Manifest

The pre-pass `bmod_kind` must match the execution plan's registration line: `skill` for a member, `record` for a module's record folder, `record+skill` for a single-skill module, `none` for a plain skill.

Fix a mismatch here: write the missing `bmod.toml`, help and record edits from the shape the line names, `shapes/single-skill-module/shape.md` or `shapes/multi-skill-module/shape.md`. Dependencies and install below fills the dependency lists.

## Refine

Scope Refine by case:

- Built or converted full skill: all five lenses (`lenses/lens-architecture.md`, `lenses/lens-determinism.md`, `lenses/lens-leanness.md`, `lenses/lens-customization.md`, `lenses/lens-trigger.md`), up to two rounds (rerun pre-pass and lenses once if a high or critical finding was fixed), then `cut_check.py` and Checker.
- Small skill (only `SKILL.md` and optional `help/*.md`, no scripts, no `customize.toml`): `lenses/lens-leanness.md` and `lenses/lens-trigger.md`, one round, `cut_check.py`, no Checker.
- Edited skill: `lenses/lens-leanness.md` (plus `lenses/lens-trigger.md` when `SKILL.md` frontmatter changed) scoped strictly to the files `edit` touched, one round, leaving untouched files alone, then `cut_check.py` and Checker on changed files.
- Scaffold with `[TODO:` markers, package, or migrate: skip Refine (Handoff offers full review).

Copy `{target}` to `{reports_folder}/<YYYYMMDD-HHMMSS>-<skill>-before/`, unless convert already made that copy this session (after edit, this copy holds the post-edit state before Refine). Launch one subagent per active lens in parallel, giving each the pre-pass JSON, `{target}`, any touched-file scope from edit, and the absolute paths of its lens file, `canon.md`, `lenses/lens-contract.md`, and `lenses/standards.md`. Run inline one at a time if subagents are unavailable, and say so.

Apply without asking what changes no behavior: a defect against the standards or the canon's tests (including canon test 10 findings) whose `proposed_smallest` keeps every rule; the lean literal version is the default, and the checks below guard it.

Put the rest to the user in one list, each with its fix, before applying any of it: a finding that changes what the skill does or how it sounds (a cut rule, a persona line, a split into two skills) or undoes the approved execution plan (name, purpose, shape, location). When the user asked to move fast, apply none of these and list them in the summary.

Run `uv run "{skill-root}/scripts/cut_check.py" <copy> "{target}"`, adding `--protect-text` with `{reports_folder}/<YYYYMMDD-HHMMSS>-<skill>-protected.txt` when the execution plan named passages to keep verbatim. Restore, from the copy, each `lost` item that no finding meant to remove.

When Checker applies, launch one subagent per changed prose file with the absolute path to `roles/checker.md` plus `<file>`, `<old file>`, `{target}`, and the plan's `<decisions>`. Restore each loss and meaning change as the shortest literal sentence that states it, and apply any `shorter_wordings` that fix remaining canon test 10 defects.

Last, say in chat what changed, one line per file; the token table from `cut_check.py`'s `tokens` (before, after and percent per file, and the total); and what was left for the user, with its why.

## Checks

Run `uv run "{skill-root}/scripts/check_skill.py" "{target}" --project-root "{project-root}" --run-tests` (adding `--outside-bmad` outside BMAD-METHOD); fix findings until clean (stop after three failed fixes on one finding and show it). After a scaffold, leave `[TODO:` findings for the user.

## Cost

Rerun the pre-pass when anything changed since it ran, then report `SKILL.md` load cost (`skill_md_tokens`) and description length (`description_chars`) as facts, not thresholds.

## Trigger eval

Skip when the description still contains `[TODO:`; otherwise offer it once, unless it ran this session, and run it on a yes. Using `triggers` from `prepass.py` (`triggers.path` resolves to `<evals_dir>/triggers.json` inside a repo or `{target}/evals/triggers.json` outside one), if `triggers.exists` is false, write `triggers.path` from the discovery: 8 to 10 queries that should fire, varied in wording and buried in larger requests, and 8 to 10 near misses that share vocabulary but should not. Then invoke the `bmad-eval` skill in trigger mode on `{target}` with `triggers.path`.

When the description is revised from failures, change its contexts and anchors, never paste a failed query's words into it, and show the revision before applying it.

## Dependencies and install

See what is installed:

- Skills inventory and records: `uv run "{skill-root}/scripts/registry.py" --project-root "{project-root}"` (`skills` lists each installed skill with its `description`).
- Agents: `uv run "{project-root}/_bmad/scripts/roster.py" --skill "{skill-root}" --project-root "{project-root}"`.
- Modules and their help: `uv run "{project-root}/_bmad/scripts/knowledge.py" --root "<skills root>" --digest`.

From the discovery, decide for each installed skill: `required_skills` when the new skill invokes it, `recommended_skills` when it helps beside it, nothing otherwise.

Write them into `bmod.toml`: under `[bmod]` for a single-skill module or a need of the whole module, under the member's `[skill]` for one member's need. Use a plain name for a skill from the same source, `{ skill = "<name>", source = "<source>", version = "<min>" }` for another, version optional.

For anything named but not installed, offer to install it; never install unasked.

When the built skill replaces another, record the old name in the module record's `retired.toml`: `renamed = [{ from, to }]` for a successor, `removed` for a skill that is gone. `bmad setup` then deletes the stale install and moves its `_bmad/custom/` files.

Smithy does not publish. When the user names a marketplace or registry, fetch its current docs.

## Handoff

Tell the user:

- Where the skill is.
- When it was written where their agent reads skills: that it is live now, and that updates are theirs to make because the skills CLI will not track it. Otherwise, how to make it live: a symlink into that folder, or `npx skills add <repo> --skill <name>` once it is pushed.
- One request to try first.
- How it is registered. For its own record: ask `bmad setup <code>`, which creates the module's scripts folder and asks its questions. For a member: the record files that changed. For a plain skill, once: `bmad` help, setup and update checks will not see it.

Offer, not run: a review (`modes/review.md`) and a baseline eval with the `bmad-eval` skill on the user's own cases.

When a module plan is recorded at `{reports_folder}/bmod-<code>-build/plan.md`, mark this member built there, run the checks on the record, and offer the next member in its build order; on a yes, load `discover.md` for it.
