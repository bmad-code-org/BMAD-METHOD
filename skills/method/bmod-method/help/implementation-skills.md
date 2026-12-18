---
title: "Implementation Skills in Detail"
when: "bmad-agent-dev (Amelia): spec drafting, build, auto mode, AC proof, review"
tags: [implementation, bmad-agent-dev, amelia, auto, spec, result, contracts, replan, refined-story, bmad-build, bmad-build-auto]
related: [method/review-choices, method/ticketing-and-epics, method/preparing-a-repo-for-agents]
---

# Implementation Skills in Detail

Amelia (`bmad-agent-dev`) is the single builder for stories, specs, features, diff simplification (`SIMPLIFY`), refactors (`REFACTOR`), debugging (`DEBUG`), black-box E2E tests (`TEST`), bug fixes, and unattended runs: she builds directly from specs or tickets, drafts a quick spec first when no spec is supplied, tests, reviews per your configured depth, writes a compact result receipt, and commits locally (never pushes). `bmad-build` and `bmad-build-auto` remain installed as deprecated compatibility aliases usable by name from users, wrapper skills, or orchestrators (`bmad-build-auto` preserves legacy `bmad-loop` output contracts, and both emit a one-line notice pointing to `bmad-agent-dev`).

## Spec readiness, drafting & contract loading

- **Accepted inputs:** Ticket ref (`1.2`, story file, or title), `spec-*.md` or user intent file, clear free-text fix, an existing result/plan to resume, or conversation context (interactive runs orient when omitted; `auto` halts `blocked`). Pass `auto` (or `interactive=false`) for unattended single-ticket or factory runs (`Halt after planning.` supported).
- **Spec readiness & quick specs:** Tickets, stories, `spec-*.md`, and user intent files go straight to code (pausing first if the code contradicts them or leaves material requirements open). In `interactive` mode with no spec or ticket file supplied, Amelia recommends any fitting specialist skill when scope is larger or drafts a quick `spec-<slug>.md` (skipping Q&A when already clear), then offers refining, a fresh-session handoff prompt, or building now.
- **Straight to Amelia vs. Sofia standalone `backlog/` ticket → Amelia:** Go straight to Amelia for clear fixes or single-slice features needing no board tracking. Start with Sofia (`bmad-agent-po`) for a standalone `backlog/story-<slug>.md` when you want formal EARS refinement or Obeya/external-tracker tracking.
- **Ticket `context:` & repo-native standards:** Reads the input, linked `context:`/`references:`/`companions:`/`sources:` docs, and relevant repo guides (`TESTING.md`, `ARCHITECTURE.md`, `DESIGN.md`, `GLOSSARY.md`, `docs/adr/`) if present (plus `AGENTS.md`, `REVIEW.md`, `CODING_STANDARDS.md`, and `CONTRIBUTING.md` if present on non-cold reviewers), keeping ticket files, `spec-*.md`, and intent files immutable unless a contradiction is flagged.
- **Compact result receipt (`<slug>-result.md`) & AC proof:** Writes `<slug>-result.md` beside tickets or specs inside `{initiative_folder}/`, or in `{initiative_folder}/` for outside repo files and remote inputs (updating an existing `-result.md` or `-plan.md` if present). Records YAML frontmatter, `## Verification & AC Proof`, and `## Review`, advancing ticket status to `built` via `tickets.py mark`.

## Review, process knobs & midstream changes

- **Review effort, orchestration & single verified fix pass:** Every `BUILD`, `ORCHESTRATE`, `DEBUG`, and `REFACTOR` keeps all active `workflow.review_levels` selectable at runtime (default `workflow.review = "medium"`): `none`, `low` (inline two-pass), `medium` (scaled fresh-context reviewer subagents), or `high` (4 parallel focused reviewers + 3-state verification + verified fix pass + post-fix fresh gap sweep). Customize levels or `review_model`, fix confirmed findings in one pass ensuring checks pass, and pass `orchestrate` (or `workflow.orchestrator = true`) for a conductor keeping parent context small over large stories or multi-story epics (`method/review-choices`).
- **Proof, follow-ups, and knobs:** Subtle findings require a failing repro test before adding defensive guards; out-of-scope findings never interrupt mid-build — interactive closeout asks whether to tackle them next, append to `deferred-work.md`, or ignore (`auto` appends to `deferred-work.md` and lists `Follow-ups:`). Customize `commit`, `verify_commands` (replaces auto-discovery when set), `extra_review_lenses`, and `on_complete`.
- **Midstream pivots/blockers:** Start a fresh chat with Sofia (`bmad-agent-po`) to `REPLAN` ("this changed, what now") rather than patching future stories ad hoc.
