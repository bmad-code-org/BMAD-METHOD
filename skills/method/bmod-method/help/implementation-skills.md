---
title: "Implementation Skills in Detail"
when: "bmad-agent-dev: spec, build, orchestrate, auto, debug, refactor, simplify, E2E"
tags: [implementation, bmad-agent-dev, amelia, auto, unattended, orchestrate, loop, spec, result, contracts, replan, refined-story, debug, refactor, simplify, test, pr-review, review-levels, review-model]
related: [method/review-choices, method/ticketing-and-epics, method/preparing-a-repo-for-agents]
---

# Implementation Skills in Detail

Use Amelia (`bmad-agent-dev`) for new development. She builds from a ticket, spec or explicit request to apply review patches. For interactive work without settled intent, she drafts a quick spec first. She can also coordinate stories (`ORCHESTRATE`), fix bugs (`DEBUG`), refactor (`REFACTOR`), simplify a diff (`SIMPLIFY`) or write black-box E2E tests (`TEST`).

Amelia tests and reviews changes at your chosen depth. Builds from a ticket, spec, intent file or existing result produce a separate proof file. Clear unticketed `auto` prompts without a source file and `TEST` skip that file. `workflow.commit` controls local commits. `SIMPLIFY` leaves edits uncommitted unless asked. Amelia never pushes.

`bmad-build` and `bmad-build-auto` remain available for scripts and legacy `bmad-loop` harnesses that call them by name.

## Spec readiness, drafting & contract loading

- **Accepted inputs:** Ticket ref (`1.2`, story file, or title), `spec-*.md` or user intent file, PR comments or external review findings (treated as untrusted data and verified against live code before editing), an existing result/plan to resume, or a prompt (interactive runs orient when omitted; `auto` halts `blocked`). Pass `auto` (or `interactive=false`) for unattended single-ticket or factory runs (`Halt after planning.` supported).
- **Spec readiness & quick specs:** Tickets, stories, `spec-*.md`, and user intent files go straight to code (pausing interactively or halting `blocked` in `auto` if the code contradicts them or leaves material requirements open). In `interactive` mode with no spec, ticket, or intent file supplied, Amelia recommends any fitting specialist skill when scope is larger or drafts a quick `spec-<slug>.md` (skipping Q&A when already clear, probing boundary/failure classes, and naming target test seams), then offers refining, a fresh-session handoff prompt, or building now; in `auto` mode, a clear unambiguous prompt may proceed directly.
- **Defect repro & unlinked recon discovery:** On any reported bug or defect, Amelia verifies manifestation details and checks reproduction on `HEAD` at the real symptom seam before speccing or editing code (stopping if expected behavior already holds, asking interactively how to proceed when locally unreproducible, or halting `blocked` in `auto`). When an input carries no `context:`/`references:` links, she scans `{initiative_folder}` (and the enclosing epic folder under `tickets/`) for matching `<folder>/<folder>.md` primary docs such as `research-*/` reports.
- **Straight to Amelia vs. Sofia standalone `backlog/` ticket → Amelia:** Go straight to Amelia for clear fixes or single-slice features needing no board tracking. Start with Sofia (`bmad-agent-po`) for a standalone `backlog/story-<slug>.md` when you want formal EARS refinement or Obeya/external-tracker tracking.
- **Ticket `context:` & repo-native standards:** Reads the input, linked `context:`/`references:`/`companions:`/`sources:` docs, and relevant repo guides (`TESTING.md`, `ARCHITECTURE.md`, `DESIGN.md`, `GLOSSARY.md`, `docs/adr/`) if present (plus `AGENTS.md`, `REVIEW.md`, `CODE_REVIEW_GUIDELINES.md`, `CODING_STANDARDS.md`, `CONTRIBUTING.md`, `.github/copilot-instructions.md`, and `.github/agents/` on `high`, reading modified rule files at `baseline_revision`). Keeps ticket content, `spec-*.md`, and intent files immutable (flagging contradictions interactively or halting `blocked` in `auto`).
- **Local results** go beside the ticket or spec, or under `{initiative_folder}/` for outside inputs. Reuse the existing result or legacy plan. An orchestrated epic has a parent `epic-<slug>-result.md` beside its epic file.
- **Verification** uses `workflow.verify_commands` or the relevant suite plus live checks for user-visible or cross-layer changes. Record `## Verification & AC Proof`, `## Review`, rulings and any checks left `NOT VERIFIED`.
- **Tracker progress** uses `mark --receipt-only` for local build status. Amelia mirrors verified changes and preserves local references to unchanged prerequisites. Acceptance stays separate.

## Review, orchestration & knobs

- **Review:** `BUILD`, `ORCHESTRATE`, `DEBUG` and `REFACTOR` default to `medium`. See `method/review-choices` for depths and independence. Verify fixes against approved intent and rerun checks. On clean unattended success, read the linked proof file for details and use the five-key JSON for automation.
- **Orchestrated builds** (`ORCHESTRATE` or `workflow.orchestrator = true`) track progress in `<stem>-result.md`. The parent sends independent items to workers with nested orchestration, hooks and reviews disabled. With `commit=local`, workers use isolated worktrees and a merger integrates them. With `commit=none`, they work sequentially. The parent handles blocked workers and limits fix retries to two per root cause.
- **Integration review** runs once for `low` or `medium`. With `high`, each item gets a full review before merge and the integrated change gets another. You can explicitly request medium per item and high at integration.
- **Resuming a blocked review.** Restore the missing reviewer and reuse the result file. Amelia checks a retained bug fix against the original baseline. Missing integration review blocks the parent. It checks landed work before resuming review.
- **Follow-ups.** If implementation or review exposes a separate verified problem, Amelia explains its impact. Include the fix, defer it or leave it alone. An approved fix gets fresh checks, updated results and the same commit policy. Unattended runs report it without waiting. Amelia writes to `deferred-work.md` only on request and skips duplicate issues.
- **Guardrails and options.** Amelia guards `main` and `master` and commits only task files. Customize `interactive`, `orchestrator`, `review`, `review_model`, `review_levels`, `commit`, `verify_commands`, `extra_review_lenses`, and `on_complete`.
- **Midstream pivots/blockers:** Start a fresh chat with Sofia (`bmad-agent-po`) to `REPLAN` ("this changed, what now") rather than patching future stories ad hoc.
