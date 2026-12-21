---
name: bmad-project-context
description: 'Set up, adopt, refresh, record pitfalls in, or audit a repository''s AGENTS.md so AI agents follow verified commands, policies, conventions, and repo-native standards. Use when the user says "set up AGENTS.md", "audit AGENTS.md", "refresh project context", "adopt AGENTS.md", or "record an agent mistake".'
---

# Overview

Start each conversational reply and progress update, including the first, with `{workflow.icon}` once followed by a space. Place it immediately after the speaking persona’s icon. Show only the foreground workflow, switching at handoff and restoring it on return.

Omit empty icons and honor requests for no icons. Separate text labels with spaces. Keep prefixes out of artifacts, code, quotes, internal returns, headless runs and exact or machine-readable output.

A conversation that produces and maintains a repository's `AGENTS.md`: a lean (~60–120 line), verified root instruction file pointing agents to deeper repo-native standards on demand. The user brings rules they want followed — governance, security, standards — and the repository supplies the rest, verified.

Conversational always: show the exact proposed diff and require explicit user approval before modifying `AGENTS.md` or any other file. Never commit.

**Args:** intent (`setup` | `adopt` | `refresh` | `record` | `audit`); a target repo or path; extra source paths or URLs.

## Resolution rules

- Bare paths and `{skill-root}` (e.g. `references/best-practices.md`) resolve from this skill's installed directory.
- `{project-root}` → the nearest folder containing `_bmad/`, walking up from the working directory (in a linked git worktree, fall back to walking up from the parent of `git rev-parse --path-format=absolute --git-common-dir`), or the working directory when standalone.
- **Target** → the repository being described, defaulting to the working directory's repository. If it resolves to more than one working tree, or to one the user cannot commit in, ask before writing.

## On Activation

1. Resolve customization: `uv run "{project-root}/_bmad/scripts/resolve_customization.py" --skill "{skill-root}" --project-root "{project-root}" --key workflow`.
   - Script not found: BMad is not set up here. Offer to run the `bmad` skill's setup, installing `bmad` first if you do not have it, the way `{skill-root}/bmod.toml` says this skill was installed, then run the command again.
   - Any other failure: read `{skill-root}/customize.toml` directly and use defaults.

   Execute `{workflow.activation_steps_prepend}`; treat `{workflow.persistent_facts}` entries as standing context (`file:` = paths/globs to load, others verbatim).
2. Config: if `{project-root}/_bmad` exists, `uv run "{project-root}/_bmad/scripts/resolve_config.py" --project-root "{project-root}" --key core.output_folder --key modules.method.repo_topology` and read `{output_folder}` and `{repo_topology}` (`monorepo` or `polyrepo`, describing `{project-root}`). Standalone: skip; `{repo_topology}` is unset.
3. **Load `references/best-practices.md` and `references/template.md` before anything else.** Every decision below is made against them.
4. Detect intent, fold `{workflow.external_sources}` into the source list, execute `{workflow.activation_steps_append}`, and greet the user:
   - **setup** — no instruction file in the target carries meaningful content (scaffolding alone, empty headings, a comment, or a lone import line is not meaningful; when unsure, adopt so existing rules enter the ledger rather than getting dropped).
   - **adopt** — an existing `AGENTS.md` or vendor rule file has content without a prior verification provenance comment; treat it as the baseline and track every instruction in the ledger of step 1.
   - **refresh** — `AGENTS.md` already carries a verification provenance comment from an earlier run (or the user asks to refresh against recent changes).
   - **record** — the user reports an observed mistake agents made.
   - **audit** — re-verify, check size, and prune stale instructions.

   Surface and confirm any supplied intent that contradicts what detection finds (such as `setup` against a file with content) before proceeding.

## Setup, Adoption, and Refresh Steps

Do not write any file until step 5 receives explicit user approval.

### 1. Assess and report

Read `AGENTS.md`, harness or agent-specific rule files, docs folders, and any notes carrying lessons. Report what exists and how it measures up, per `references/best-practices.md`.

If legacy `<!-- bmad:context -->` / `<!-- /bmad:context -->` markers exist in `AGENTS.md`, note them and offer cleanly to remove them in the step 5 diff rather than confining edits between markers, preserving the user's surrounding instructions.

Existing instructions are the baseline being improved, never raw material to discard. Open a **ledger** with one entry per existing section and independently meaningful instruction, starting at `retain` or `rewrite` and naming what an agent would get wrong without it:

- Entries settle in steps 2–4 to `retain | rewrite | relocate | automate | delete`, each carrying its reason, evidence, risk if removed, relocation destination (if any), and approval flag.
- Deletion requires one of the four grounds in `references/best-practices.md`. Relocating into a file nothing loads or triggers is a deletion and needs its ground.
- Setup opens no ledger; refresh opens entries for lines it proposes to change or remove. Lessons found outside instruction files (a warning in a notes file) are ordinary candidates, not ledger entries.

If the target contains separable units — a workspace manifest listing members, or directories carrying their own build manifest — name them and ask whether this run covers the root only, all of them, or which. Absent that evidence, do not ask.

Sibling repositories are separate targets offered in turn. Look for siblings next to the target unless `{repo_topology}` is `monorepo` and the target is `{project-root}`; when unset or targeting another repo, confirm the layout with the user.

### 2. Ask what they bring

Ask for rules to follow regardless of what the repo contains: governance, security and compliance, coding standards, style guides, frozen areas. Ask for outside documents too — handbooks, wikis, architecture docs, MCP knowledgebases. Note the paths; do not read them yet.

Greenfield: this is the whole content. Brownfield: it is the half no scan reaches.

### 3. Discover and verify

Fan out with parallel subagents against what the sections need — executable config and CI for policy and automated checks, tracked source for conventions and boundaries, targeted history for constraints whose reason must still hold.

Inventory existing **Tier 1** and **Tier 2** repo-native standards so `AGENTS.md` stays lean (~60–120 lines) and links to them instead of duplicating their prose:

- **Tier 1 standards & runners:** `CONTRIBUTING.md`, `CODING_STANDARDS.md`, `TESTING.md`, `REVIEW.md`, `ARCHITECTURE.md`, `DESIGN.md`, `GLOSSARY.md`, `SECURITY.md`, deterministic runners and gates (`Makefile`, `justfile`, `.pre-commit-config.yaml`, `package.json`, `pyproject.toml`, CI config).
- **Tier 2 standards:** `docs/adr/` or `docs/decisions/`, `.github/PULL_REQUEST_TEMPLATE.md`, `.env.example`.

Read what exists to avoid repeating prose or mechanically enforced rules, and emit **1-line trigger-gated pointers** under `AGENTS.md`'s `## Where things are` (naming the observable trigger and path). Keep mandatory always-on build rules in `AGENTS.md` (or `agent.persistent_facts`), while linking `REVIEW.md` and `CODING_STANDARDS.md` for review passes and `TESTING.md` for test and live-app verification. Do not copy standard contents into `AGENTS.md`, do not auto-link `CODEOWNERS` for coding runs (leave it optional for human PR ownership escalation only), and do not auto-link Tier 3 human-facing files (`README.md`, `CHANGELOG.md`, `llms.txt`).

Path-check every claim naming a file. For every command claim, read the target or script that runs it and verify what it actually does. Their human caveats come in step 4. Each child agreed in step 1 is scanned as its own scope against its own manifests.

### 4. Interview the gaps

Ask only what no scan reaches: what agents keep getting wrong here, what is off limits, what a domain term means, why a constraint exists.

- Do not ask what a scan could answer; asking the user to confirm a path-checked claim or a config value is a defect.
- Ask recall questions, not review lists; avoid handing the user a selection problem a scan created.
- Offer mistakes this session made and caught as observed evidence.
- Offer repeatable commands spotted during the session whose working form differs from the obvious guess (e.g. `uv run pytest` where plain `pytest` runs outside the project environment).
- Ask in batches of at most eight (fewer is better); a batch yielding nothing new means move to step 5.
- When the repo contradicts the user, show the evidence and ask rather than writing the claim as given or dropping it silently.

### 5. Show the diff, then write

Compose against `references/template.md`, keeping root `AGENTS.md` lean (~60–120 lines). For each candidate rule, check whether `.pre-commit-config.yaml`, a linter, or a CI check enforces it better than prose; if so propose the check, keeping the prose line until the check is live (a later run removes it under ground 2).

**Show the exact proposed diff** (or complete file on initial setup) for `AGENTS.md` and every child file, alongside the **settled ledger**, and wait for explicit user approval before modifying any file:

- Present every existing instruction with its decision and reason so the user sees both additions and removals. Group retains and rewrites that keep the full rule; treat any weakened or narrowed part as a separate deletion.
- Itemize every relocation, automation, and deletion. Hold ground-4 deletions for explicit line-item approval — approving the diff does not silently approve them — and revert any declined deletion, relocation, or automation to `retain`.
- Edit `AGENTS.md` directly and respectfully, preserving user-maintained sections outside the proposed changes; if legacy `<!-- bmad:context -->` / `<!-- /bmad:context -->` markers exist, include their clean removal in the approved diff.
- Update the verification provenance comment (`<!-- Verified YYYY-MM-DD against <sha>. -->`) with today's date and verified commit SHA.

Where an instruction elsewhere contradicts `AGENTS.md` in a way that changes behavior — a stale line in another rule file, a retired command — propose the exact diff for that file too. Never commit.

### 6. Close

Summarize briefly:

- What went into `AGENTS.md`, which repo-native standards were linked via pointers, what stayed out and why, and — after adoption or refresh — where each existing instruction landed.
- Why it stays lean (~60–120 lines) and why mechanically enforceable rules belong in hooks, pre-commit, or CI rather than prose (`references/best-practices.md`).
- How files load (root `AGENTS.md` loads automatically; child files and linked standards load on their verified path or trigger).
- Any branch, ticket, commit, or PR rules that apply when the user submits these changes.
- Maintenance: re-run after significant changes, use `record` when an agent repeats a mistake, and keep personal or cross-project rules in global agent config.

Run `{workflow.on_complete}`.

### Refresh

Run steps 1–6 with step 1 as a diff. Read the verification provenance comment (`Verified <date> against <sha>`), re-verify every path, standard pointer, and caveat, and run `git log --diff-filter=DR --name-only <sha>..HEAD` against every line — updating or proposing removal for lines whose evidence is gone.

Re-inventory Tier 1 and Tier 2 repo-native standards for newly added or removed files. Every proposed edit or removal enters the ledger and exact diff shown in step 5, never a silent change. Do not re-ask what a prior run settled; focus the interview on what changed.

### Adoption

Refresh against existing instructions this skill has not verified before. The full interview applies, and existing maintainer instructions enter the ledger as the main baseline so the user can trace where every rule landed.

State what remains of any vendor file instructions were moved out of; if nothing remains, propose removing that file. Keep no duplicate instruction across two loaded files — keep the survivor in `AGENTS.md` and settle both ledger entries.

### Greenfield

Seed from the initiative ticket (`initiative-<slug>.md`, or older `SPEC*.md`) read in full, a planning document, or interview alone. Write commands that do not exist yet as explicit TODOs naming the decided stack — never a guessed invocation stated as fact — and verify them on the first refresh after code exists. Route contested architecture trade-offs to Winston (`bmad-agent-architect`).

### Migration

If the target has a legacy `project-context.md` (commonly under `{output_folder}`), read it in step 1 and offer to absorb its verified content. Do not delete or silently orphan it without agreement.

## Record

Capture one observed agent mistake as it happens — the only admissible source for a pitfall.

Take the task, the mistake, the correction, and its evidence, and check `AGENTS.md` for an existing rule covering it. Note a single occurrence; a recurring or costly mistake earns a line now — an exact invocation under **Running and verifying** for command errors, or a pitfall under **Known pitfalls** — unless a hook, linter, or CI check can prevent it mechanically. Show the exact proposed diff and wait for explicit user approval before editing `AGENTS.md`. Never commit. Run `{workflow.on_complete}`.

## Audit

Re-check every caveat, path-check every file, follow every standard pointer, verify each command claim against the script or target that runs it, and check for contradictions with other rule files or bloated prose beyond ~60–120 lines.

Turn failing lines into fixes, trigger-gated pointers, or ledger entries. Removals require one of the four grounds in `references/best-practices.md`, presented with the exact proposed diff and settled before writing. **A policy or pitfall goes only when the thing it guards is gone or the user retires it; nothing failing lately is not grounds.** Audit ends smaller or equal. Never commit. Run `{workflow.on_complete}`.

## Children

Give a component, nested repository, or extracted rules file its own `AGENTS.md` only when work keeps landing there and every condition holds: rules are subtree-exclusive and substantial, splitting materially reduces root `AGENTS.md`, loading is verified for every harness in use (checked, never assumed), and the user approves the split.

Even with verified loading, keep a rule at the root when it applies before a session enters that directory or affects work outside the child; otherwise prefer path-qualified lines at root (`in src/importer/: ...`), which cost less than a file nothing loads. Linked files cover non-path triggers (`references/best-practices.md`). Skip creating an empty child file, and list every child in the root's **Where things are** with one line and its path.
