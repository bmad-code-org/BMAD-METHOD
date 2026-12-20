# Discover

Outcome: one compact execution plan confirmed in chat before any file is written. Bare paths resolve from `{skill-root}`.

## Infer first, ask only real gaps

Mine conversation and workspace context before asking. When goal, consumer, and scope are clear — or the user asks to move fast — infer sensible defaults and present the execution plan directly.

Check existing skills, templates and effective overrides first. Prefer the smallest change that solves the problem. When uncertain ask for a concrete failure and what must keep working. Accept a correction immediately. If the user declines, stop.

Ask only for gaps that change shape, behavior, or location:

- Outcome and intended user, splitting work when ownership or independent reuse warrants it.
- Consumer and what must be true for them to act without this conversation.
- Trigger phrases users type and nearby requests to ignore.
- Non-inferable know-how, local conventions, or repeated corrections.
- Where it runs (personal setup, team with known tools, or general users).

Propose EARS and pragmatic ASD-STE100 as the output contract only for technical specs, requirements, tickets, invariants, or policies consumed by coding agents, QA verifiers, or compliance reviewers.

## Pick the shape

Name only the single shape required (an agent offering coached documents also uses `document-template`):

- **Coached document session:** prefer `document-template` alone, then `agent` carrying templates, and a standalone skill only when coaching fails. A standalone template needs only document, reader, real example, offering agent, and file path; skip Registration and load and read `shapes/document-template/shape.md` in full on approval.
- **Consistent judgment or voice** — `agent`. Identify the decision the stance improves or the tone the user wants. Offer a menu when it aids discovery.
- **Personal history** — `memory-agent` when one owner needs learned facts, corrections and recall across sessions. Name what survives and what stays private. Keep shared policy in a project source. Ask about taught capabilities, unattended work and outside folders only when relevant.
- **Render-time template substitution:** `rendered` only on explicit Jinja request; plain `customize.toml` avoids renderer coupling unless teams swap prose inside steps or capabilities.
- **Everything else:** `plain-skill`, including skills with inline shell commands or an earned script.

Personal skills need no `customize.toml`; personal agents keep only persona and activation steps there until team overrides are needed.

## Push back when warranted

Challenge thin ideas once before committing to a build:

- Point out when a request is a one-off prompt or belongs in `AGENTS.md`.
- Follow `canon.md`'s three-rung prose, inline shell, and script ladder; propose a bundled script only when Rung 3 requires it.
- Ask what edge-case input breaks it and which installed skills to require or recommend.

A skill encoding a recurring format, preference, or persona needs no bare-model proof test.

For a disputed benefit, compare the natural request against a minimal alternative on one decision and one boundary. Preserve unexercised constraints. Offer `bmad-eval` customization mode if an existing override might explain the gap.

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

Use what the user has already approved. Present remaining decisions together and wait for agreement before writing. Validate technical assumptions such as update paths even when the plan came from the user.

- **Name:** kebab-case; module code prefix for module skills, user/org prefix for standalone (`bmad-` is reserved for `bmad-code-org` modules).
- **Outcome and consumer:** one line stating output, consumer, and bar.
- **Description draft:** written to `canon.md` (load and read `canon.md` in full first if unread).
- **Shape:** `plain-skill`, `agent`, `memory-agent`, `document-template`, or `rendered`, with one line on why.
- **Registration:** `single-skill-module`, member of `bmod-<code>`, or unregistered plain skill, with one line on why.
- **Approach:** `lean` (default), `eval-loop` (for `bmad-eval` proof or trigger tuning), or `scaffold` (starter `[TODO:]` files only).
- **Location** — prefer the approved path, then `{workflow.skills_folder}` or the repository source folder. Keep unfinished scaffolds outside active installs.
- **Files:** one line per file, starting with zero scripts unless Rung 3 of `canon.md` justifies one.

A standalone document template plan lists only document, reader, template id, file path, and offering agent.

On approval, set `{target}`, then load and read in full `approaches/lean.md` (`lean` or `scaffold`), `approaches/eval-loop.md` (`eval-loop`), or `shapes/document-template/shape.md` (standalone document template).
