---
title: 'Start in an Existing Codebase'
description: Start BMad work in a repository that already exists, including what to prepare, how much planning a change needs, and how Build treats your conventions.
sidebar:
  order: 1
---

Start with the change you need to make. If you know the behavior and how to check it, give the task to [Amelia](../agents/amelia-dev.md). If you're unsure which parts of the system depend on it, [ask Deep Recon to trace it](#trace-a-behavior-with-deep-recon). You can do either without generating a guide to the entire repository.

For a small change, bug fix (`DEBUG`), refactor (`REFACTOR`), diff cleanup (`SIMPLIFY`), or E2E suite (`TEST`), go straight to [bmad-agent-dev](../build/build-a-change.md). For a larger change, one capability that needs several stories, plan an epic (a cohesive feature container). When product questions are open, [John](../agents/john-pm.md), the Product Manager (`bmad-agent-pm`), writes an epic PRD first; when they are settled, go straight to [Sofia](../agents/sofia-po.md), the Product Owner (`bmad-agent-po`). She writes the requirements and breaks them into ordered stories. Then run `bmad-agent-dev` on each story (or use `ORCHESTRATE` across the epic). When the epic is finished (or after any session or branch), run `bmad-retrospective` to turn friction into sharper checks and rules (and record the epic verdict), and keep the local result files (and any legacy build plans) because they track live status and review history. For multi-feature work, follow [How BMad Works](../start/how-bmad-works.md#size-and-stakes).

Too little planning costs one Build run, because Build reads the code first and stops to ask when intent is unclear. Too much planning produces documents nobody reads. When you are unsure which path fits, ask `bmad` in your chat instead of guessing. It inspects the project, answers questions like "I have an existing Rails app, where should I start?", and suggests next steps at the end of each workflow.

Often the codebase is enough to start, though pairing it with a short, verified block of agent instructions in `AGENTS.md` prevents repeated mistakes across sessions.

:::note[Introducing BMad to an Existing Team]
If you are a product manager or engineering manager rolling BMad out on an established repository, you do not need an upfront documentation pass before engineers start shipping. Begin with a small verified `AGENTS.md` block, run a few bounded changes through `bmad-agent-dev`, and add specs or architecture docs only when multi-story work calls for them. When you want a structured look at how well a repository supports AI-assisted delivery (test speed, conventions, modularity, and guardrails), ask [Winston, the System Architect](../agents/winston-architect.md) to run an agent-readiness assessment.
:::

## Trace a Behavior with Deep Recon

For a list of callers with line numbers, ask your assistant directly. Use `bmad-deep-recon` when understanding a behavior or past decision takes enough investigation that future agents would benefit from a written reference. For a repository-wide guide, start with what readers need to understand and refine the proposed questions together.

```text wrap
/bmad-deep-recon Do the invoice download and scheduled email use the same CSV writer? Trace both paths, find the tests for names containing commas and check Git history for why the paths differ. Cite the code and flag anything you can't confirm.
```

Review the proposed scope and steer it toward the failure or decision you care about before approving it. You can investigate this project, another local checkout or a remote repository. For the CSV example, a call diagram can show where both paths meet and which caller sets the quoting option.

Open the cited HTML report offline. Check which conclusions the tests support and which failure scenarios still need reproducing. Deep Recon automatically passes the report to Distill, which saves a Markdown note beside it. The note describes the paths in words and links back to the report.

Give Amelia the note and the change you want. Ask her to reproduce the problem through the affected interface. Deep Recon reads code without running or editing it. To review local edits, use [code review](../build/review-a-change.md).

After a change, ask [Deep Recon](../reference/skills-and-agents.md#bmad-deep-recon) to compare the earlier report against the new revision. For example, the CSV writer may be unchanged while a caller passes a different quoting option. The updated report explains what changed and preserves the original. Keep instructions that apply across tasks in [Project Context](./set-and-maintain-project-context.md).

## Prepare Project Context, or Skip It

`bmad-project-context` writes a small, verified block of agent instructions into your repository's `AGENTS.md`. See [Set and Maintain Project Context](./set-and-maintain-project-context.md) for how to run it.

Run it when agent instructions are missing, stale, or untested. Skip it when the repository already has an `AGENTS.md`, `CLAUDE.md`, or editor rule file that your team maintains, or when agents already have reliable project instructions in place.

Skipping it will not break a Build run, although agents may repeat the same repo-specific mistake until someone records the rule. You can run `bmad-project-context` at any point, including a refresh or audit partway through a project.

## Plan Around What Already Exists

When a change needs a PRD (Product Requirements Document), have John (`bmad-agent-pm`) read your existing documentation and code before writing requirements. If a PRD ignores what the repository already does, expect rework once Build meets the real code.

UX design with [Sally](../agents/sally-ux-designer.md) (`bmad-agent-ux-designer`) is optional. Run it when the change introduces or alters screens, flows, or interaction patterns, and skip it for small tweaks to screens you already like. Running UX with nothing new to design wastes a pass, while skipping it when new patterns are needed leads to inconsistent screens across stories.

Architecture work with [Winston](../agents/winston-architect.md) should build on your existing architecture files and a scan of the live codebase. When proposed decisions do not account for what the code already does, teams end up with duplicate components or conflicting patterns discovered during implementation. See [Design UX and Architecture](../plan/design-ux-and-architecture.md) for how both workflows fit into planning.

## Build Follows What It Finds

You do not need to inventory your team's conventions ahead of time. On every build run, `bmad-agent-dev` inspects the repository alongside any repo guides present (`TESTING.md`, `ARCHITECTURE.md`, `DESIGN.md`, `GLOSSARY.md`, `docs/adr/`), notes reusable helpers and ADR conflicts, guards `main`/`master`, reproduces reported bugs on `HEAD` before speccing or editing, and follows local conventions without stopping to ask whether to match the codebase.

If you want a change to break an existing pattern, say so in the request and record why in the spec so later sessions follow the new rule. If you dislike a pattern but have no plan to migrate it, leave it unmentioned so Build stays consistent with the surrounding code. Changing one file while leaving the rest untouched creates two competing patterns with no record of which one wins.

## Practice Guides and Walkthroughs

Use the guide that matches how you want to learn:

- Follow [Change an Existing Codebase](../scenarios/change-an-existing-codebase.md) for a concise scenario with copy-and-paste prompts for onboarding, exploration, and your first change.
- Try [Walk Through an Existing Codebase](../start/walk-through-an-existing-codebase.md) for a guided hands-on tutorial in a small room-booking app with no planning docs.
- Try [Getting Deeper](./getting-deeper.md) if you are a developer who wants a deeper walkthrough in a real Django checkout, covering one bounded Build and a three-story epic.
