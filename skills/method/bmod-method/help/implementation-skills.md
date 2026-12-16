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
- **Spec readiness (no upfront code plans):** When a ticket, story, `spec-*.md`, or intent file is provided, Amelia builds straight from it without drafting an upfront file-level code plan (pausing only if live code contradicts it or a material decision would require guessing). Unticketed requests that leave nothing material to guess also go straight to code without creating `_bmad-output/` files. Whenever an unticketed request in `interactive` mode would require guessing on any material decision, she enters interactive spec shaping: recommends any fitting installed specialist skill in a fresh chat if deeper discovery/slicing/UX/architecture fits better (while letting you stay with her), asks concise code-grounded questions with defaults, writes `spec-<slug>.md`, and offers refining further, a copy-ready fresh-session handoff prompt, or building now (never editing code before explicit approval).
- **Straight to Amelia vs. Sofia standalone `backlog/` ticket → Amelia:** Go straight to Amelia for clear fixes or single-slice features needing no board tracking. Start with Sofia (`bmad-agent-po`) for a standalone `backlog/story-<slug>.md` when you want formal EARS refinement or Obeya/external-tracker tracking.
- **Ticket `context:` & repo-native standards:** Reads the story (or entry), its `context:` paths (`DESIGN.md`, `EXPERIENCE.md`, architecture contracts), `AGENTS.md`, and trigger-gated repo standards (`CONTRIBUTING.md`, `ARCHITECTURE.md`, `DESIGN.md` on UI edits, `SECURITY.md`, `CODEOWNERS`, and base-branch `REVIEW.md`), keeping ticket files, `spec-*.md`, and user-supplied intent files immutable.
- **Compact result receipt (`<slug>-result.md`) & AC proof:** On ticketed, `spec-*.md`, or intent-file builds, writes a compact `<slug>-result.md` receipt (beside local input files, or in `{initiative_folder}/` for remote inputs; legacy `*-plan.md` resumes stay supported) holding `status`, `baseline_revision`, `## Verification & AC Proof` mapping every traced ID verbatim to post-edit file:line and executed test results, and `## Review`, advancing ticket `status` to `built` via `tickets.py mark` (or `blocked` with `blocked_reason`) and reporting genuine out-of-scope pre-existing bugs as 1-line `Follow-ups:` bullets in the closing summary.

## Review, process knobs & midstream changes

- **Independent review depth & loops:** Every `BUILD`, `DEBUG`, and `REFACTOR` honors your configured `workflow.review` without silent downgrade: `thorough` default (one pointer-only blind reviewer subagent), `quick` (inline diff review), `cross-model` (second model family when supported), or `none` (`method/review-choices`), capped by `max_loops`. Customize `commit` (`local` | `none`), `verify_commands`, `extra_review_lenses`, and `on_complete` per project or run, and invoke `SIMPLIFY` on demand for post-build cleanup.
- **Midstream pivots/blockers:** Start a fresh chat with Sofia (`bmad-agent-po`) to `REPLAN` ("this changed, what now") rather than patching future stories ad hoc.
