---
title: Learn and Adjust
description: 'The Learn and adjust activity: wrap up finished epics, handle mid-flight scope changes, triage follow-ups, and turn recurring lessons into permanent team rules.'
sidebar:
  order: 1
---

Use this page after a session, branch, or finished epic, when requirements change mid-flight, or when follow-ups build up across runs. Learn and adjust turns real work friction into sharper automated checks and repo rules, records an epic verdict before closure, and routes mid-flight changes back to the right document.

| | Learn and adjust |
| --- | --- |
| **You start with** | A finished epic, a mid-flight change, or follow-up findings from builds |
| **You produce** | Sharper automated checks, `REVIEW.md` / `CONTRIBUTING.md` / `TESTING.md` / `GLOSSARY.md` / leaner `AGENTS.md` updates, an epic retrospective verdict when wrapping up an epic, a closed epic or initiative, and updated specs |
| **It is done when** | The verdict is recorded, the work is closed, and action items or follow-ups are filed, turned into rules, or explicitly dropped |
| **Skip it when** | Rarely at an epic boundary, since this is the check no single story review performs. Mid-epic, run it only when a change or follow-up calls for it |
| **What comes next** | Plan the next epic in [Plan the Work](../plan/plan-the-work.md), or close the initiative once its epics finish |

Pick the step that matches what you have:

| You have | Use | See |
| --- | --- | --- |
| A finished session, branch, or epic whose stories are built, done, or dropped | `bmad-retrospective` (and Sofia validates and closes the epic when wrapping up an epic) | [Finish an Epic](#finish-an-epic-or-initiative) |
| A requirement that changed while you were building | Sofia: "this changed, what now" | [A Change Mid-Flight](#a-change-mid-flight) |
| A change that breaks a PRD, UX design, or shared architecture | The owning agent first (John, Sally, or Winston), then Sofia | [A Change Mid-Flight](#a-change-mid-flight) |
| Follow-up issues surfaced during builds or reviews | Turn real issues into `backlog/` tickets with Sofia | [Follow-Up Findings](#follow-up-findings) |
| The same agent mistake in two sessions or reviews | `bmad-retrospective`, `bmad-project-context` (`AGENTS.md`), and `bmad-customize` | [Turning Lessons into Team Rules](#turning-lessons-into-team-rules) |

## Finish an Epic (or Initiative)

Before closing an epic, confirm all of its tickets (stories, bugs, and spikes) have finished. Stories left at `built` already count as finished for a retrospective, and you can verify them and ask [Sofia](../agents/sofia-po.md) to mark several done in one plain-English message:

```text wrap
/bmad-agent-po mark stories 1.1, 1.2, and 1.3 done
```

Next, run `bmad-retrospective` in a fresh chat (or ask [Amelia](../agents/amelia-dev.md) to run it for you):

```text wrap
/bmad-retrospective 1
```

The retrospective mines real session logs, result files, specs, legacy build plans, `## Review` / `## Code Review` blocks, `Ruling:` lines, `NOT VERIFIED` AC proof rows, `deferred-work.md`, blockers, and VCS history to propose user-approved environment improvements (automated checks, `REVIEW.md`, `CONTRIBUTING.md`, `TESTING.md`, `GLOSSARY.md`, pruning stale rules, leaner `AGENTS.md`, navigation, and tooling) and writes a compact `epic-<slug>-retrospective.md` inside the epic folder with a verdict (`accepted`, `accepted-with-open-items`, or `rejected`) without modifying ticket statuses. See [Finish an Epic](./finish-an-epic.md) for how the five self-improvement lenses and epic verdicts work.

Once you have decided what to do with any action items, ask Sofia to close the epic:

```text wrap
/bmad-agent-po close the door check-in epic
```

Sofia runs a closure check against the epic's requirements and completion criteria and waits for your confirmation. If you ask her to close an epic before running a retrospective, she offers to run `bmad-retrospective` first. To inspect the epic's diff yourself block by block before merging, you can also run `bmad-walkthrough` on the epic's PR or commits.

When every epic inside an initiative finishes (or every child initiative inside a program finishes), ask Sofia to close the initiative or program the same way. Closing every child never closes the parent automatically; Sofia runs the parent's closure check against its overall outcome and asks you to confirm.

## A Change Mid-Flight

Requirements change while code is being built. Tell Sofia "this changed, what now", explaining what shifted and where the decision came from. She reads the affected spec, its history, its stories, the linked PRD, UX, and architecture files, and the work already completed. She explains whether the underlying requirement changed or only how it is delivered, names the builds to pause and the documents that no longer hold, and proposes options: adjust remaining stories, add a follow-up story, roll back built code, or cut scope. You make the call.

- When requirements change, she updates them in place while keeping existing requirement IDs stable, and tells you which stories are now stale.
- Finished stories are never silently rewritten; they stay as the historical record while a new story carries the change.
- Work that no longer belongs is marked dropped with the reason recorded, and any dependent stories are unblocked.
- When a change invalidates a PRD, UX designs, or shared architecture, Sofia stops and lists the fresh chats you need, in order: [John](../agents/john-pm.md) (`bmad-agent-pm`), then [Sally](../agents/sally-ux-designer.md) (`bmad-agent-ux-designer`), then [Winston](../agents/winston-architect.md) (`bmad-agent-architect`). She gives you a brief for each and finishes the replan once their updates land; she never edits their files herself.

Every adjustment is logged as a dated decision in the touched tickets. If the change started in an upstream document, update that document with its owning agent first (John for a PRD, Sally for UX, Winston for shared architecture), then bring it to Sofia. On a formal team workflow, follow the sequence in [Plan Inside an Organization](../plan/plan-inside-an-organization.md#when-requirements-change-mid-flight).

:::note[Example: the room booker]
In the [room booker](../start/how-bmad-works.md#the-example-app), an office meeting-room app, facilities shortens the no-show window to 10 minutes while epic 2 is one story in. John updates the PRD first:

**You:**

```text wrap
/bmad-agent-pm update the check-in PRD: facilities set the no-show window to 10 minutes
```

Then you bring the update to Sofia:

**You:**

```text wrap
/bmad-agent-po this changed, what now: the no-show window is 10 minutes, see prd-check-in/
```

**Sofia:** The core requirement changed, not just implementation detail. The no-show rule keeps its tracking ID and now says 10 minutes. Story 2.1 was already built with 15 minutes and its plan records that: keep 2.1 as built and add a new story to update the window to 10 minutes? Story 2.2 has not started yet and will use 10 minutes directly.

**You:** Yes.

**Sofia:** Added story 2.3 and logged the dated decision on both the initiative and epic 2.
:::

## Follow-Up Findings

`bmad-agent-dev` builds fix verified in-scope defects right away; standalone `bmad-code-review` either applies verified fixes (`fixes=apply`, with an interactive option to leave patch findings as action items when a result/plan file exists) or hands patch findings off as action items (`fixes=handoff`). When an interactive `bmad-agent-dev` run surfaces out-of-scope findings (pre-existing bugs, unrelated issues, or follow-up ideas), Amelia lists them at the end without interrupting mid-build and asks whether to tackle any next, append them to `deferred-work.md`, or ignore them (`auto` appends real ones to `deferred-work.md` and lists them under `Follow-ups:`). Standalone `bmad-code-review` records deferred items under `## Code Review` on result files or legacy plans and appends `[Review][Defer]` entries to `deferred-work.md`.

Nothing turns a follow-up into a ticket automatically. When a follow-up matters, ask Sofia (`bmad-agent-po`) to file it in `backlog/` or fold it into the next epic; leave minor noise out of disk state.

## Turning Lessons into Team Rules

A retrospective is most valuable when recurring mistakes stop happening in future runs. You can invoke `bmad-retrospective` after any session, branch, or epic — or update your standing rules directly:

- Run `bmad-retrospective` to surface unwired automated checks, route judgment rules into `REVIEW.md`, workflow guardrails into `CONTRIBUTING.md`, test conventions into `TESTING.md`, and domain terms into `GLOSSARY.md`, prune stale or ignored lines, and apply exact diffs only on approval.
- Run `bmad-project-context` to maintain a lean `AGENTS.md` with verified commands, pitfalls, and trigger-gated pointers so every future coding and review session reads them automatically.
- Invoke `bmad-customize` to wire repo-native checks (`verify_commands`), append custom code-review lenses (`extra_review_lenses`), adjust default review levels (`review`, `review_levels`, `review_model`), or add team-specific planning checks for Sofia, John, Sally, or Winston.

Taking two minutes to record a recurring lesson after an epic prevents repeating the same fix in the next one.
