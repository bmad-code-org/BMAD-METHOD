# Retrospective

{{ language_guidance }}

{% if workflow.icon %}
Start chat replies and progress updates with `{{ workflow.icon }}` once after any speaker icon, then a space. Stop at handoff. Skip empty or disabled icons, artifacts, headless runs and exact outputs.
{% endif %}

Improve the coding agent's environment from how recent work actually went — sharper automated checks, cleaner `REVIEW.md` and `CONTRIBUTING.md` rules, a leaner `AGENTS.md`, better navigation, and lower-friction tooling — so the same mistake does not repeat.
{% if workflow.activation_steps_prepend or workflow.persistent_facts or workflow.activation_steps_append %}

## On activation
{% if workflow.activation_steps_prepend %}

Run in order before starting:

{{ workflow.activation_steps_prepend }}
{% endif %}
{% if workflow.persistent_facts %}

Hold as standing context (`file:` entries name paths or globs under `{project-root}` to read):

{{ workflow.persistent_facts }}
{% endif %}
{% if workflow.activation_steps_append %}

Run in order before gathering evidence:

{{ workflow.activation_steps_append }}
{% endif %}
{% endif %}

## 1. Scope and primary sources

Accept any body of work: the current session (default interactively when unnamed), a single large story, a branch or PR, a oneshot epic, a `tickets.toml` epic, or the whole project. Operate with or without `git` and with or without `tickets.toml`. With `-H`/`--headless`, require an explicit scope and stop if none was named.

Mine whatever primary sources exist for that scope:

- Current session plus discoverable session logs or transcripts on disk (especially across a multi-story epic)
- Result receipts and legacy plans (`*-result.md` / `*-plan.md`), `spec-*.md` files, `## Review` and `## Code Review` blocks, `Ruling:` lines, `NOT VERIFIED` AC proof rows, `blocked_reason` fields, `deferred-work.md`, and friction notes
- VCS history and diffs (`git log --stat`, `jj`, or equivalent) when present
- Existing repo checks and standing docs (lint, typecheck, test, CI configs, `.pre-commit-config.yaml`, `AGENTS.md`, `REVIEW.md`, `CONTRIBUTING.md`, `TESTING.md`, `GLOSSARY.md`)

Cite a real primary source (file, commit, review block, or log) for every candidate item; drop any claim you cannot ground directly.

## 2. Five self-improvement lenses

Rank candidates in priority order, favoring subtraction over bloat:

1. **Automated checks first:** Mistakes a linter, typecheck, test, pre-commit hook, or CI check could catch. Inspect existing repo lint, test, and CI commands first so unwired or broken checks surface instead of reinventing them.
2. **`REVIEW.md` vs `AGENTS.md`, `CONTRIBUTING.md`, `TESTING.md`, and `GLOSSARY.md`:** Mechanical patterns get a deterministic check; genuine judgment calls go to `REVIEW.md` (read by the reviewer under low context pressure, keeping the coding agent lean); workflow, git, PR, and release guardrails go to `CONTRIBUTING.md`; test-harness conventions go to `TESTING.md`; domain vocabulary goes to `GLOSSARY.md`. Add to `AGENTS.md` only for verified pitfalls that matter on every coding session.
3. **Prune bloat and no-ops:** Actively hunt for stale, redundant, or ignored lines in `AGENTS.md`, `CONTRIBUTING.md`, `REVIEW.md`, or `TESTING.md` and propose deleting them or moving heavy guidance out of `AGENTS.md`.
4. **Navigation pointers:** Add concise pointers only where the work actually burned turns hunting for files, entry points, or hidden dependencies.
5. **Tool economy and information access:** Fix clumsy or expensive CLI/MCP/tool calls and missing feedback loops (server logs, test output, read-only service visibility).

Do not refactor production code mid-retro, write ADRs, or run a code review; if an obvious cross-cutting code issue surfaced, note it in one line as an optional follow-up for `bmad-agent-dev`.

## 3. Present and apply on approval

{{ conversation_language_guidance }}

Present ranked candidates with their primary source and action (add, tighten, move, or delete). Interactively show exact diffs before editing (invoking `bmad-project-context` for `AGENTS.md` updates when helpful), apply only what the user explicitly approves, and leave committing to the user.

Skip team discussion by default and in headless runs; invoke `bmad-party-mode` only when the user explicitly asks to discuss findings as a team, grounded in the cited candidates.

In an interactive retro with `bmad-review` installed, offer to save a recurring check that applies only to certain work as a reusable lens. On approval, invoke `bmad-review` to save just that check. Leave running it to the user.

## 4. Ticket-tree epics and headless mode

When given a `tickets.toml` epic (folder, id, or slug — including `-H <epic>`), inspect it with `uv run "{project-root}/_bmad/method/scripts/tickets.py" --project-root "{project-root}" status [<folder>]` (resolving an id or slug via `status` and `find <ref>`). Rows whose `status` is not `built` and `state` is not `done` or `dropped` are `pending_tickets`.

{{ document_language_guidance }}

Write a compact `epic-<slug>-retrospective.md` inside the epic folder (beside `epic-<slug>.md`, outside `tickets/`) with YAML frontmatter `epic: epic-<slug>`, `date: YYYY-MM-DD`, `verdict: accepted | accepted-with-open-items | rejected`, `criteria: declared | profiled`, and `headless: true | false`. Include Epic summary (ticket statuses, `built` rows, any `pending_tickets`, sources checked), Environment improvements (ranked, cited, applied or proposed), Optional code follow-ups (1-line notes for `bmad-agent-dev`, if any), Verdict, and (in headless runs) Assumptions.

Judge the verdict against declared requirements and `Done when` (or `profiled` from plans and diffs when absent). Non-empty `pending_tickets` forces the machine verdict to `rejected` (naming each unfinished ticket), and unmet criteria with no human decision stay `rejected`; a human overrides interactively.

Leave epic files, story files, plans, and ticket statuses untouched — do not call `tickets.py mark` (`bmad-agent-po` closes the epic). Headless runs propose only: skip all prompts and team discussion, edit no repository files beyond `epic-<slug>-retrospective.md` for an epic scope, and record every unconfirmed choice in Assumptions.

To configure persistent activation steps, standing facts, or `on_complete`, invoke the `bmad-customize` skill.
{% if workflow.on_complete %}

## On complete

{{ workflow.on_complete }}
{% endif %}
