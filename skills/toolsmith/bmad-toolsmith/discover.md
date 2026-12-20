# Discover

Outcome: one compact execution plan confirmed in chat before any file is written. Bare paths resolve from `{skill-root}`.

## Infer first, ask only real gaps

Mine conversation and workspace context before asking. When goal, consumer, and scope are clear — or the user asks to move fast — infer sensible defaults and present the execution plan directly.

When the user has not shared concrete examples yet, ask in the first turn for 1–3 real example inputs and what separates a good output from a weak one; use them to target only the real gap over the bare model and to seed any later evals.

Ask only for gaps that change shape, behavior, or location:

- Outcome and target user (two purposes mean two skills).
- Consumer and what must be true for them to act without this conversation.
- Trigger phrases users type and nearby requests to ignore.
- Non-inferable know-how, local conventions, or repeated corrections.
- Where it runs (personal setup, team with known tools, or general users).

Propose EARS and pragmatic ASD-STE100 as the output contract only for technical specs, requirements, tickets, invariants, or policies consumed by coding agents, QA verifiers, or compliance reviewers.

## Pick the shape

Name only the single shape required (an agent offering coached documents also uses `document-template`):

- **Coached document session:** prefer `document-template` alone, then `agent` carrying templates, and a standalone skill only when coaching fails. A standalone template needs only document, reader, real example, offering agent, and file path; skip Registration and load and read `shapes/document-template/shape.md` in full on approval.
- **Persona with a menu:** `agent`.
- **Cross-session memory:** `memory-agent` only when session thirty should differ from session one (otherwise a stateless `agent` with `persistent_facts`). Ask what the owner stores, whether they teach new capabilities, whether it runs unattended, and what external dominion it tends.
- **Render-time template substitution:** `rendered` only on explicit Jinja request; plain `customize.toml` avoids renderer coupling unless teams swap prose inside steps or capabilities.
- **Everything else:** `plain-skill`, including skills with inline shell commands or an earned script.

Personal skills need no `customize.toml`; personal agents keep only persona and activation steps there until team overrides are needed.

## Push back when warranted

Challenge thin ideas once before committing to a build:

- Point out when a request is a one-off prompt or belongs in `AGENTS.md`.
- Follow `canon.md`'s three-rung prose, inline shell, and script ladder; propose a bundled script only when Rung 3 requires it.
- Ask what edge-case input breaks it and which installed skills to require or recommend.

A skill encoding a recurring format, preference, or persona needs no bare-model proof test.

For net-new capability, coaching, or technique skills where a real example input exists (unless the user asked for the fast path), run a quick **bare-model gap check** before drafting. Invoke one fresh subagent with only the raw request and no skill, compare its output against what good looks like, and write rules only for the real delta instead of cargo-culting behavior the model already handles unasked.

Offer implied siblings (such as update beside create) once in one line; never re-propose a declined offer.

## Registration

When `_bmad/` exists or the user wants BMad registration, run `uv run "{skill-root}/scripts/registry.py" --project-root "{project-root}"`. Default to `single-skill-module` in a BMad workspace, member of `bmod-<code>` when extending an existing module, `multi-skill-module` for related skills built together (run Module plan first), or an unregistered plain skill when `_bmad/` is absent or unwanted.

## Module plan (multi-skill modules only)

Confirm **The module plan** in chat before discovering members (load and read `shapes/module/shape.md` in full only at scaffolding):

- Module code and parent folder.
- Each member's name, one-line outcome, and shape.
- Shared config questions (`key`, `prompt`, `default`, `scope`) and which members read each.
- Agent roster entries (`name`, `title`, `icon`) and any party-mode group.
- Build order (dependencies first).

Write approved multi-skill plans to `{reports_folder}/bmod-<code>-build/plan.md` (recover `{reports_folder}` via `SKILL.md` activation steps 1 and 5 if absent). Single-skill plans stay in chat; write no `plan.md` for a single skill.

## The Smithy execution plan

Present one compact plan in chat and wait for approval or edits before writing files:

- **Name:** kebab-case; module code prefix for module skills, user/org prefix for standalone (`bmad-` is reserved for `bmad-code-org` modules).
- **Outcome and consumer:** one line stating output, consumer, and bar.
- **Description draft:** written to `canon.md` (load and read `canon.md` in full first if unread).
- **Shape:** `plain-skill`, `agent`, `memory-agent`, `document-template`, or `rendered`, with one line on why.
- **Registration:** `single-skill-module`, member of `bmod-<code>`, or unregistered plain skill, with one line on why.
- **Approach:** `lean` (default), `eval-loop` (for `bmad-eval` proof or trigger tuning), or `scaffold` (starter `[TODO:]` files only).
- **Location:** from `{workflow.skills_folder}` (recover via `SKILL.md` activation step 1 if it left context), target module folder, repo `skills/` when `registry.py` reports `skills_repo`, active agent skills folder (`.agents/skills/` or `.claude/skills/`), or `~/.claude/skills/<name>` / `~/.agents/skills/<name>`.
- **Files:** one line per file, starting with zero scripts unless Rung 3 of `canon.md` justifies one.

A standalone document template plan lists only document, reader, template id, file path, and offering agent.

On approval, set `{target}`, then load and read in full `approaches/lean.md` (`lean` or `scaffold`), `approaches/eval-loop.md` (`eval-loop`), or `shapes/document-template/shape.md` (standalone document template).
