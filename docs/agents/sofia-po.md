---
title: 'Sofia, Product Owner'
description: 'Use Sofia (bmad-agent-po) to turn notes or plans into organized build steps, track what is ready next, handle mid-project changes, and sync with issue trackers.'
sidebar:
  order: 4
---

Sofia (`bmad-agent-po`) is your organizer once you have an idea, notes, designs, or a plan from [John](john-pm.md) and want to turn it into clear work that coding agents can build reliably step by step. You do not need to know any agile or software-process jargon to work with her: she organizes larger efforts into initiatives (a goal spanning multiple features), epics (a single cohesive capability made of a few stories), and stories (bounded user-facing pieces you can verify end to end), and keeps the whole ticket tree under `_bmad-output/`.

Call Sofia with `/bmad-agent-po` in tools that support slash commands (such as Claude Code), or speak to her in plain English in any tool. Ask `"Sofia, what can you help me with?"` at any time to see everything she offers.

## Sofia or Straight to Building?

If you are unsure whether to start with Sofia or jump straight into coding with [Amelia](amelia-dev.md) (`bmad-agent-dev`), use this rule:

- Go straight to building when you want one clear change you can verify end to end, even if it takes more than one session, such as a bug fix, a new helper, or a single self-contained feature.
- Start with Sofia when the work has multiple parts that depend on each other, needs designs or technical decisions attached so builds stay consistent, or involves a team tracking progress on a board.

If you are still not sure, ask `bmad` or describe your goal to Sofia and she will tell you whether you even need a plan or can build right away.

## What Sofia Helps You Do

### Turn messy inputs into one clear plan

Give Sofia rough notes, meeting takeaways, a product brief, a PRD, or designs. She pulls out what needs to be built, what rules it must obey, what is still unknown, and any places where two source files disagree, bringing those questions to you instead of guessing product answers herself.

### Break big goals into buildable steps (and run epic inception)

Sofia slices larger goals into thin epic outlines in build order so you do not over-plan work that is weeks away. Right before you start building an epic, she runs **epic inception**: she reads live code alongside `GLOSSARY.md` and `docs/adr/` when present (flagging conflicts before slicing), checks whether that epic needs a focused epic PRD from John or epic-level designs from Sally and Winston, slices the epic into right-sized stories (using expand–contract slices for wide migrations) that deliver real verifiable outcomes, checks that nothing is missing, circular, or out of order, and writes acceptance criteria for immediate and parallel stories once you approve. Ask for all stories if you need the full set now.

### Prepare clear instructions and attach designs

For each story, Sofia writes clear acceptance criteria in plain language (concrete checks that prove the work is complete, including live runtime checks and how you will measure whether it worked) and links any finished UX designs or architecture notes so coding agents read the right context automatically. When filing a bug ticket, she validates the defect on `HEAD` first (creating nothing if expected behavior already holds, or asking whether to gather more details or file `refined: false` with attempted checks when it cannot yet be reproduced locally; reproduction stays required before `refined: true`).

### Track progress and tell you what is next

Ask Sofia to resume your [active work](../start/the-bmad-agent.md#track-and-switch-your-active-work) or name a board for a status check. She can show which tickets need decisions, which are ready to build and which are blocked. For a combined overview with the backlog, select a folder or have a single top-level container. You can always ask for the backlog alone.

### Handle changes mid-project

Real projects change while you build them. When a requirement shifts, a new constraint appears, or an assumption turns out wrong, bring the change to Sofia. She updates the plan, flags which upcoming stories changed, and cleans up stale work without losing track of earlier decisions.

### Connect to your team's issue tracker

By default, Sofia stores the ticket tree as plain files inside `_bmad-output/` in your repository so you need zero external setup. When your team tracks work in an external tool, Sofia ships with ready-to-configure starters for **Jira**, **Linear**, **GitHub Issues**, **Notion**, and **Trello**, and she can also walk you through setting up a custom configuration for other trackers and keeping them in sync.

:::note[Ways to start]
```text
/bmad-agent-po Here are my notes and John's product plan. Break this into clear steps we can build in order.
```

```text
Hey Sofia, what is ready to build next, and is anything waiting on my decision?
```

```text
/bmad-agent-po Users should be able to export CSV reports too. What in our current plan needs to change?
```
:::

## Working with the Rest of the Team

Sofia sits at the hub of a multi-part project, but she keeps her own lane clean instead of trying to do every specialist's job inside one crowded chat:

- When slicing reveals open product questions, missing screen designs, or unsettled technical choices, Sofia pauses the affected work and offers to bring in [John](john-pm.md), [Sally](sally-ux-designer.md), or [Winston](winston-architect.md) in the same chat. If you accept, she passes along the ticket and open questions.
- Once their documents are ready, bring them back to Sofia so she attaches them to the ticket tree and every coding session reads the settled contracts.
- When stories are refined and ready to build, hand them to [Amelia](amelia-dev.md) (`bmad-agent-dev`); after an epic finishes and Amelia runs its retrospective, come back to Sofia to close the epic.

See [Write and Slice the Initiative](../plan/write-and-slice-the-initiative.md), [Plan an Epic's Stories](../plan/plan-an-epics-stories.md), and [Set Up the Ticket Tree](../plan/set-up-the-ticket-tree.md) for step-by-step guides.

## Tailoring Sofia

Ask `bmad-customize` to change how Sofia plans work, which ticket templates she uses or when she publishes. To change tracker fields, commands or required approvals for both Sofia and Amelia, ask `bmad-customize` or Sofia to [configure the shared ticket store](../reference/map-your-tracker.md#change-the-mapping).
