---
title: How BMad Works
description: BMad's four activities and the artifacts they share, the key terms, the ticket that serves as the spec at each level, and how to tell where your work starts.
sidebar:
  order: 1
---

Read this page to see how BMad's skills fit together before you pick one. If you already have BMad installed, the fastest way to learn what to run next is to ask [The BMad Agent](./the-bmad-agent.md) (`bmad`) directly in your coding tool chat.

BMad works on an intent of any size in four activities and keeps what you decide in one place, the ticket, so every new coding session builds from the same specification. You start where your inputs are and skip what does not apply.

Depending on your AI coding tool (such as Claude Code, Codex, or Cursor), you invoke a skill by typing its name with a prefix or in plain text, such as `/bmad`, `$bmad`, or `bmad`. Examples in these guides use `/bmad` syntax, and plain skill names work in chat when your tool supports them.

## Key Terms

| Term | Meaning |
| --- | --- |
| **Skill** | A named command you invoke inside your AI coding tool to run a specific job, such as building a change or reviewing code. |
| **Agent** | A specialist persona (such as Mary the Business Analyst or Sofia the Product Owner) that guides you through decisions and runs the right skills for its role. |
| **Initiative** | A top-level project container grouping several related capabilities toward one outcome, such as a new product or a major feature set. |
| **Epic** | One cohesive capability that a person can see working by itself, made up of one or a few stories. |
| **Epic inception** | The just-in-time planning pass right before you start building an epic, when Sofia expands that epic's outline, offers any needed epic-level PRD, UX design, or technical design, and writes its approved stories while later epics stay thin. |
| **Story** | One complete, bounded piece of user-facing behavior that you can verify end to end. |
| **Program** | An optional container above initiatives used when multiple related initiatives share portfolio outcomes or cross-team rules. |
| **PRD** | Product Requirements Document: a shared written agreement on what a product or feature must do, who it serves, and what is out of scope. |
| **Ticket tree** | The folder structure inside your project where BMad stores initiatives, epics, stories, and their linked planning documents. |

## The Four Activities

![BMad's four activities in a row, each with its own starting point, writing to shared project artifacts that bmad reads to name the next step; Build repeats for the next story, a blocked story or changed requirement goes to Learn and adjust, and Learn and adjust returns to Plan](/diagrams/activity-map.svg)

| Activity | Question it answers | It ends with | Main skills and agents |
| --- | --- | --- | --- |
| [Clarify](../clarify/clarify-the-idea.md) | Why build it, and is it worth it? | A clear intent: what should be true, what must not change, and what is out of scope | Mary (`bmad-agent-analyst`) for briefs, business cases, PRFAQs, `bmad-brainstorming`, and `bmad-deep-recon`; also `bmad-distill` and `bmad-forge-idea` |
| [Plan](../plan/plan-the-work.md) | What exactly, how, and in what order? | Requirements in the ticket, any shared UX or technical decisions, and stories ready to build | John (`bmad-agent-pm`), Sofia (`bmad-agent-po`), Sally (`bmad-agent-ux-designer`), and Winston (`bmad-agent-architect`) |
| [Build and verify](../build/build-and-verify.md) | Does it work as intended? | Reviewed, tested, committed code that a person has marked done | Amelia (`bmad-agent-dev`), `bmad-code-review`, and `bmad-walkthrough` |
| [Learn and adjust](../learn/learn-and-adjust.md) | What should we change? | Each finished epic reviewed with a verdict and closed, and mid-flight changes routed back into the plan | Amelia (`bmad-retrospective`), then Sofia (`bmad-agent-po`) to validate and close or replan |

The activities are not a sequence. A small fix starts at Build and verify, a rough idea at Clarify, and a change mid-flight at Learn and adjust. You can go back to any activity and repeat it at each level, and most work never touches every skill.

At the end of an epic, mark its stories done, run the retrospective on the finished epic, and then ask Sofia to validate and close it.

To see every activity once, from the brief to the closed epic, follow [Part 3 of Walk Through Three Routes](./walk-through-three-routes.md#part-3-full-route). For the same process with a team, its sign-offs, and what to do when requirements change, see [Plan a Feature as a Team](../scenarios/plan-a-feature-as-a-team.md).

## Commands You Can Use Anytime

You can use [Advanced Elicitation (AE)](../clarify/advanced-elicitation.md) and [Party Mode](../customize/run-multi-agent-discussions.md) in the current chat, even in the middle of another skill. Say **AE** for a second look at the last answer. Say **Party Mode** to open a discussion you can steer.

| You want | What to try |
| --- | --- |
| To see what an answer overlooked | `AE` shows a short scene and proposes an improvement. |
| A revised answer without the dialogue | `AE direct` |
| Several ways to challenge the same answer | `AE 3` tries three approaches and gives you one recommendation. |
| To weigh a trade-off with your agents | `Party Mode, should we ship this week or wait for the import fix?` |
| To know what to run next | `bmad, what's next?` |
| Agents that follow your repository's conventions | [`bmad-project-context`](../existing-codebases/set-and-maintain-project-context.md) |
| A skill that behaves differently for your team | [`bmad-customize`](../customize/customize-bmad.md) |
| A way to build, test or improve your own skills and agents | Smithy, Eval and Optimize in [BMad Toolsmith](../toolsmith/toolsmith.md) |

Suppose an agent suggests postponing the import fix. You type **AE**. In the scene, a new customer opens an empty account and has no way to bring their data over. AE suggests offering a manual import. To explore the trade-off, say “Party Mode, can our support team handle that for every new customer?”

## Who Does What

Each role on a software team has a specialist agent you can talk to in plain language. See [Meet the Agents](../agents/agents.md) for a fuller guide to working with them.

| Role | Agent | How they help |
| --- | --- | --- |
| Business analyst | [Mary](../agents/mary-analyst.md) (`bmad-agent-analyst`) | Explores rough ideas, researches markets, competitors, or your own codebase, and writes briefs, business cases, and PRFAQs to decide whether and why something is worth building |
| Product manager | [John](../agents/john-pm.md) (`bmad-agent-pm`) | Plans work at any scale, from tightening a small idea or scoping a prototype to writing a full PRD or launch plan |
| Product owner | [Sofia](../agents/sofia-po.md) (`bmad-agent-po`) | Turns ideas, notes, or PRDs into clear requirements and ordered stories, tracks what is ready next, and replans when scope shifts |
| UX designer | [Sally](../agents/sally-ux-designer.md) (`bmad-agent-ux-designer`) | Designs how your product looks, feels, and works: user motivations, brand identity, visual direction, screens and flows, websites, external design handoffs, and UI audits |
| System architect | [Winston](../agents/winston-architect.md) (`bmad-agent-architect`) | Settles shared technical rules, weighs build-vs-buy trade-offs, plans migrations, reviews security, and audits repos for AI coding agent readiness |
| Developer | [Amelia](../agents/amelia-dev.md) (`bmad-agent-dev`) | Builds or orchestrates changes interactively or unattended, simplifies diffs, refactors, debugs root causes, runs independent code reviews, walks you through unfamiliar code, adds end-to-end tests, and runs epic retrospectives |

Say what you want in plain words. Powered by the BMad Facilitation Engine, each agent carries deep capabilities it recommends organically in conversation — offering adaptive coaching without cluttering your coding tool with dozens of single-purpose skills. If you open an agent without a specific request, they orient you in a few short sentences and ask one starter question so you never have to memorize commands.

## Pick a Route

| You have | Route |
| --- | --- |
| An obvious, low-risk edit (typo, label rename, formatting) | Ask your AI coding tool directly with no BMad skill needed |
| One clear, self-contained change or small new app | [Make a Small Change](../scenarios/make-a-small-change.md) or [Build Your First Change](./build-your-first-change.md) |
| A clear idea with multiple connected parts and no plan yet | Sofia sizes it and writes the initiative or epic: [Write and Slice the Initiative](../plan/write-and-slice-the-initiative.md) |
| A decision made in a conversation or brainstorm with one decision-maker | [Build from a Conversation](../scenarios/build-from-a-conversation.md) |
| A quick prototype that proved an idea | [Turn a Prototype into a Product](../scenarios/turn-a-prototype-into-a-product.md) |
| A feature several people must agree on first | [Plan a Feature as a Team](../scenarios/plan-a-feature-as-a-team.md) |
| Multiple related initiatives across a larger program | [Plan Inside an Organization](../plan/plan-inside-an-organization.md) |
| Code that works but has no written decisions | [Change an Existing Codebase](../scenarios/change-an-existing-codebase.md) |
| Raw notes, a vague idea, or doubts that it is worth building | [Clarify the Idea](../clarify/clarify-the-idea.md) |
| An initiative already written | Ask Sofia "what's next?" so she reads the current state and names the next step |
| An epic whose stories are all built, or a change mid-flight | [Learn and Adjust](../learn/learn-and-adjust.md) |

:::tip[Ask BMad]
Run `bmad` and describe what you have. It follows the same routes and recommends the smallest one that fits.
:::

BMad works alongside any other skills you like (such as `grill-me`) with no lock-in. The `bmad` agent coaches them together, [Toolsmith](../toolsmith/toolsmith.md) can optimize or make third-party skills customizable for you, and when a custom skill is registered in a module, `bmad` recommends it right next to built-in skills; see [Modules and Registration](../toolsmith/modules.md#what-registering-gives-you).

## The Ticket Is the Spec

Everyday tracked work lives in a ticket tree with three levels: Initiative, Epic, and Story. When a portfolio spans multiple related initiatives, BMad adds an optional top-level **Program** container above them, and when a project only needs a single cohesive capability, you can start directly with a standalone **Epic** container without creating an initiative wrapper first.

| Level | What it is | Holds |
| --- | --- | --- |
| Program *(optional)* | Several bounded initiatives sharing portfolio outcomes or cross-domain rules | Child initiatives in build order |
| Initiative | Several capabilities toward one outcome, such as a new product or a feature set | Its epics (or stories directly for small initiatives) in build order |
| Epic | One cohesive capability that a person can see working by itself (can also stand alone at the top level) | Its stories in build order |
| Story | One complete capability a person can verify end to end; also a spike (research task) or a bug | Nothing; a local result file records its status and verification proof |

Each initiative and epic file is the single source of truth at its level. It records numbered requirements (what the work delivers), constraints (what it must obey everywhere), what done looks like, what is out of scope, and links to any shared UX or technical documents a coding session needs. Every skill working on a ticket reads that ticket first and trusts it, so later sessions do not have to re-read raw transcripts or long background notes.

Sofia, the Product Owner, writes and maintains those tickets. Her inputs can be a PRD from John, a brief from Mary, meeting notes, or designs from Sally. She lifts what they settle into the ticket with clear citations, attaches UX designs and shared architecture documents as references, and breaks each epic into ordered stories. By default, once you approve an epic's story breakdown, Sofia writes a full story file with clear acceptance criteria for each story so coding agents know exactly what to verify. If you prefer, you can ask her to leave later stories thin until you are ready to pick them up.

![The room booker's check-in feature as a ticket tree: one initiative, two epics, and their stories in build order, one marked hitl and one waiting on another](/diagrams/room-booker-ticket-tree.svg)

A story marked `hitl` (human-in-the-loop) means a person handles part of the work outside code, such as mounting a door tablet or completing a manual approval. An `after` arrow shows which story must be built first.

```text
_bmad-output/initiative-check-in/
  initiative-check-in.md        # the spec for the whole initiative
  prd-check-in/  ux-system-check-in/  arch-spine-check-in/
  tickets/
    epic-door-check-in/
      epic-door-check-in.md     # the spec for this epic
      tickets/
        story-show-each-room-on-its-door-tablet.md          # refined story criteria
        story-show-each-room-on-its-door-tablet-result.md   # build result file and status
```

Exact folder layout, IDs, and status fields are documented in [The Ticket Tree](../reference/ticket-tree.md).

## The Example App

Examples across these docs use one made-up app, the **room booker**: an office meeting-room app where staff book rooms for 15 minutes to 4 hours. The feature most examples follow is called "Check in or lose the room". It adds a tablet at each door where people check in and frees a room nobody checks into within the no-show window so someone else can book it.

Agent questions and outputs are shortened in these examples, so your own sessions will phrase things differently.

## Size and Stakes

Scope and coupling decide how many stories or epics the work needs, while stakes (from a hobby project to regulated or contracted software) decide how much planning and sign-off happens up front. A large hobby project can keep planning light, while a small change to a regulated system may need formal review. [Write a PRD](../plan/write-a-prd.md#2-choose-the-mode) explains how planning depth adjusts to stakes. High risk, unclear requirements, shared technical contracts, or multiple stakeholders pull work into planning even when the code change looks small.

![Four nested paths reuse the same unit: edit directly, run one Build, repeat Build across an epic, or repeat epic paths across a project](/diagrams/development-paths.svg)

Every size builds the same way: one build per story (or `ORCHESTRATE` coordinating fresh depth-1 workers across an epic's stories), over as many coding sessions as the work needs. Epics are split by user-visible capability and deployment boundaries, rather than by who will build them. Larger work adds shared context around each build and repeats the loop instead of switching to a different delivery process.

### How Big Each Piece Is

| Piece | Size | When it is too big or too small |
| --- | --- | --- |
| Build session | One focused goal (roughly 500 changed lines, excluding tests, in a handful of files) started in a fresh chat | Keep each build session to one goal; split independent goals into separate tickets or sessions |
| Story | One complete capability a person can see working end to end; an epic typically holds one to a few stories | Sofia merges slices that cannot be verified on their own; setup and deployment belong inside the story that needs them rather than as separate stories, and internal coding steps stay out of the ticket |
| Epic | One cohesive capability a person can see working by itself | If an epic uses "and" to glue two independent capabilities together, split it into two epics; a single-story epic is fine when it belongs inside a larger initiative |
| Initiative | Several epics toward one outcome | Work spanning multiple bounded initiatives uses a program container holding child initiatives rather than nesting epics inside epics |

Sofia sizes stories and epics by judgment. If a story turns out larger than expected, `bmad-agent-dev` keeps it as one ticket and completes it across sessions using the same story spec and result file. See [Why BMad Works This Way](./why-bmad-works-this-way.md#one-story-one-capability) for the reasoning behind this sizing.

## You Make the Calls

BMad skills investigate your repository and documents first and only ask you for choices that require human judgment. Whenever a skill has to make an assumption or leaves a question unresolved, it flags it clearly in the document or ticket for your review. Checking those flagged items is important because the next session treats written decisions as settled.

A build always stops at `built`; only you, or a script or agent session you explicitly direct, mark a story done. In an organization, people approve at five formal sign-offs before work moves forward; [Plan Inside an Organization](../plan/plan-inside-an-organization.md) lists each one.

To understand the design reasoning behind these choices, read [Why BMad Works This Way](./why-bmad-works-this-way.md).
