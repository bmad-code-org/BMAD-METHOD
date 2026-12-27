# Ship

Outcome: `{target}` passes deterministic validation, clears a lean craft check against `canon.md` and `lenses/standards.md`, wires BMad dependencies when registered, and hands off cleanly. Bare paths resolve from `{skill-root}`.

`{target}` is the skill folder, or the module folder after package or migrate (run per-skill checks on members and manifest checks on the record).

## 1. Deterministic checks

Run `check_skill.py`:

```bash
uv run "{skill-root}/scripts/check_skill.py" "{target}" --project-root "{project-root}" --run-tests
```

Add `--outside-bmad` for third-party source, even when its name starts with `bmad-`. Before repairing a flagged component, check whether the approved design needs it. Resolve errors, stopping after three failed attempts on one finding to ask the user. For scaffolds use `--draft` instead of `--run-tests`, keep `[TODO:` markers visible, label the result unfinished and stop before installation. A source check alone establishes neither runtime discovery nor activation.

From its JSON, verify `bmod_kind` matches the approved registration (`skill`, `record`, `record+skill`, or `none`); on a mismatch, load and read `shapes/module/shape.md` in full to fix it. Inspect advisories for actual reader cost or broken behavior. Length and repetition alone do not require edits.

When `init_findings` includes `memory-script-stale`, diff the local helper against the template. Preserve intentional changes and get approval before replacing it.

## 2. Lean craft check

Skip only for scaffolds with `[TODO:` markers, package, or migrate. Run this check after `eval-loop` builds too — eval passes measure staged cases, not structural leaks, duplication, or prompt bloat.

- **Single-file skill, routine edit, or small skill (1–3 small files):** load and read `canon.md` and `lenses/standards.md` in full, then review written or edited files inline against them (for edits, touch only files changed by `modes/edit.md`).
- **Larger multi-file build or conversion:** run at most one fresh reviewer subagent with `canon.md`, `lenses/standards.md`, the `check_skill.py` JSON, and `{target}` to flag high-signal craft, structure, script-ladder, or trigger defects (run inline if subagents are unavailable).

Apply clear behavior-preserving fixes directly. Leave a sound draft alone. Confirm behavior, persona or plan changes first. Treat changes to public settings and scripts as compatibility decisions.

Do not create a `<before>` copy, run `cut_check.py`, launch per-file Checkers, or fan out review lenses here — those belong to `modes/cut.md` and `modes/review.md`.

If files changed, re-run `check_skill.py` once to confirm clean, then report `skill_md_tokens` and `description_chars` from its JSON as facts.

## 3. Dependencies and install (registered skills only)

Skip for unregistered plain skills. Inspect installed capabilities:

- Skills and records: `uv run "{skill-root}/scripts/registry.py" --project-root "{project-root}"`
- Agents: `uv run "{project-root}/_bmad/scripts/roster.py" --skill "{skill-root}" --project-root "{project-root}"`
- Module help: `uv run "{project-root}/_bmad/scripts/knowledge.py" --root "<skills root>" --digest`

Record `required_skills` (invoked) and `recommended_skills` (helpful siblings) in `bmod.toml` under `[bmod]` (single-skill or module-wide) or `[skill]` (member-only), using a plain name for the same source or `{ skill = "<name>", source = "<source>", version = "<min>" }` across sources. Offer to install missing dependencies; never install unasked.

When replacing an older skill, record `renamed = [{ from, to }]` or `removed` in the record's `retired.toml`. Smithy does not publish; fetch registry docs only when the user names one.

## 4. Try the installation

For a registered build, stage a flat catalog with the packaged folders and required dependencies in a disposable project. Run `check_skill.py <flat-root> --installed`. Verify the computed update location, setup, resolved defaults and one representative override, help routing, roster and invocation from a fresh session as applicable. Check template discovery and a real `list_templates.py --template <id> --merge <output>` in scratch, including standalone templates.

On upgrades verify a prior answer and override still work. Report missing dependencies or skipped checks separately from source validity.

## 5. Handoff

Report concisely in chat:

- Skill location, and whether it is live in the agent's skills folder or how to install it (symlink or `npx skills add <repo> --skill <name>` once pushed).
- One concrete request to try first.
- Registration status (`bmad setup <code>` for a new record, updated record files for a member, or a note that unregistered skills stay outside `bmad` help and setup).

Offer once — never run unasked or repeat if declined — a full review (`modes/review.md`, at `low`, `medium`, or `high` depth) and an eval conversation through `bmad-eval`:

- **New build:** decide what (if anything) is worth evaluating (triggers, bare-model baseline, or key failure cases).
- **Edit or conversion:** run a variant eval (old versus new) or a targeted check on the failures behind the change.

On yes to an eval, invoke the `bmad-eval` skill with every built or changed file and any pain points already raised, so it aligns across the whole skill and confirms a compact coverage plan before writing `cases.json` or `triggers.json`. Confirm any resulting description revision before applying (adjusting contexts and anchors, never pasting failed queries verbatim).

When `{reports_folder}/bmod-<code>-build/plan.md` exists (recover `{reports_folder}` using the customization and reports folder instructions in `SKILL.md` if it left context), mark this member built there, verify the record with `check_skill.py`, and offer the next member in build order.
