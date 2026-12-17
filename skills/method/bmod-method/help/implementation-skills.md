---
title: "Implementation Skills in Detail"
when: "bmad-agent-dev (Amelia): spec shaping, build, auto mode, AC proof, review"
tags: [implementation, bmad-agent-dev, amelia, auto, spec, result, contracts, replan, refined-story, bmad-build, bmad-build-auto]
related: [method/review-choices, method/ticketing-and-epics, method/preparing-a-repo-for-agents]
---

# Implementation Skills in Detail

Amelia (`bmad-agent-dev`) is the single builder for stories, specs, features, diff simplification (`SIMPLIFY`), refactors (`REFACTOR`), debugging (`DEBUG`), black-box E2E tests (`TEST`), bug fixes, and unattended runs: she builds directly from specs or clear asks, shapes a concise spec first when unticketed behavior is unsettled, tests, reviews per your configured depth, writes a compact result receipt, and commits locally (never pushes). `bmad-build` and `bmad-build-auto` remain installed as deprecated compatibility aliases usable by name from users, wrapper skills, or orchestrators (`bmad-build-auto` preserves legacy `bmad-loop` output contracts, and both emit a one-line notice pointing to `bmad-agent-dev`).

## Spec readiness, shaping & contract loading

- **Accepted inputs:** Ticket ref (`1.2`, story file, or title), `spec-*.md` or user intent file, clear free-text fix, an existing result/plan to resume, or conversation context (interactive runs orient when omitted; `auto` halts `blocked`). Pass `auto` (or `mode=auto`) for unattended single-ticket or factory runs (`Halt after planning.` supported).
- **Spec readiness (no upfront code plans):** Tickets, stories, `spec-*.md`, intent files, and clear unticketed fixes go straight to code without an upfront code plan (clear unticketed fixes write zero `_bmad-output/` files).
- **Interactive spec shaping:** When an unticketed request in `interactive` mode would require guessing on a material decision, Amelia recommends any fitting installed specialist skill in a fresh chat or shapes `spec-<slug>.md` with code-grounded questions and defaults, then offers refining, a fresh-session handoff prompt, or building now without editing code before approval.
- **Straight to Amelia vs. Sofia standalone `backlog/` ticket → Amelia:** Go straight to Amelia for clear fixes or single-slice features needing no board tracking. Start with Sofia (`bmad-agent-po`) for a standalone `backlog/story-<slug>.md` when you want formal EARS refinement or Obeya/external-tracker tracking.
- **Ticket `context:` & repo-native standards:** Reads the story (or entry), its `context:` paths (`DESIGN.md`, `EXPERIENCE.md`, architecture contracts), `AGENTS.md`, and trigger-gated repo standards (`CONTRIBUTING.md`, `ARCHITECTURE.md`, `DESIGN.md` on UI edits, `SECURITY.md`, `CODEOWNERS`, and base-branch `REVIEW.md`), keeping ticket files, `spec-*.md`, and user-supplied intent files immutable.
- **Compact result receipt (`<slug>-result.md`) & AC proof:** Ticketed, `spec-*.md`, and intent-file builds write `<slug>-result.md` (beside local input files, or in `{initiative_folder}/` for remote inputs; legacy `*-plan.md` resumes stay supported). Each receipt records `status`, `baseline_revision`, `## Verification & AC Proof` mapping traced IDs verbatim to post-edit file:line and test output, and `## Review`, advancing ticket status to `built` or `blocked` via `tickets.py mark`.

## Review, process knobs & midstream changes

- **Independent review effort, levels & loops:** Every `BUILD`, `DEBUG`, and `REFACTOR` keeps all active `workflow.review_levels` selectable at runtime (default `workflow.review = "medium"`): `none` (skip), `low` (inline two-pass review, zero subagents), `medium` (scaled fresh pointer-only subagent(s), cold diff before spec), or `high` (4 parallel mechanical finders, 3-state verification, and clean-slate gap sweep). Customize levels (or add new ones like `xhigh`) via `[[workflow.review_levels]]`, set a global `workflow.review_model` or per-level `model` target, and keep fix-round re-reviews scoped up to `max_loops` (`method/review-choices`).
- **Proof, incidental bugs, and knobs:** Subtle findings require a failing repro test before adding defensive guards; optional incidental pre-existing bugs prompt interactively (ignore, record for later, fix now, or follow-up stacked PR) or log as 1-line `Follow-ups:` in `auto` mode. Customize `commit` (`local` | `none`), `verify_commands`, `extra_review_lenses`, and `on_complete`, and run `SIMPLIFY` on demand for post-build cleanup.
- **Midstream pivots/blockers:** Start a fresh chat with Sofia (`bmad-agent-po`) to `REPLAN` ("this changed, what now") rather than patching future stories ad hoc.
