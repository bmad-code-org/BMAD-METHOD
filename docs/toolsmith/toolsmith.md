---
title: 'BMad Toolsmith'
description: 'Build a skill with Smithy, test it with simulated users and measure which changes make it better.'
sidebar:
  order: 1
---

Teach your agents how you work. Then send in the ghosts.

Bring a prompt you keep retyping or a conversation where you had to correct an assistant. **BMad Toolsmith** helps you turn that experience into something other people can use. It works in any field. BMad Method is optional.

Start with Smithy or go straight to the skill you need.

| Your goal | Ask for | What you get |
| --- | --- | --- |
| “Turn this into something my team can reuse.” | **Smithy** (`bmad-toolsmith`) | A skill, agent, template or module built from your examples |
| “Find out where it breaks.” | [BMad Eval](bmad-eval.md) (`bmad-eval`) | Repeatable tests, conversations and evidence you can inspect |
| “Make it better without losing what works.” | [BMad Optimize](bmad-optimize.md) (`bmad-optimize`) | Measured changes in copies, a recommendation and a reviewable diff |

## Test a Skill in Conversation

Say you built an interview coach. It works well when you give detailed answers. When someone freezes on the first question, does the coach offer a useful hint or just repeat the question?

```text
bmad-eval, send in the ghosts. Try my interview coach with a nervous first-timer and a busy manager who wants blunt feedback. Show me where each person got stuck.
```

In [Ghost Evals](bmad-eval.md#ghost-evals), each simulated user reacts to the coach's replies in a live session. If the coach gives away the answer, ask Optimize to try two ways of offering a hint. Check which one helps the first-timer without slowing down the manager.

Already have a skill you like? Test a single request, check when the skill activates or compare results with and without it.

## What You Can Build

Smithy builds skills in the open Agent Skills format. Each skill has a `SKILL.md` file that tells compatible AI tools when to use it and how to do the work.

- Personal companions with memory that remember your history, goals, and preferences across sessions rather than starting from scratch every chat (see [Agents with Memory](agents-with-memory.md)).
- Domain specialists focused on fields such as legal review, finance, operations, teaching, writing, or software engineering.
- Repeatable workflows and coached document templates that guide anyone through complex work the same way every time.
- Shareable modules that package related skills and agents together so a team or the public can install and update them from any Git repository.

| Domain | Examples |
| --- | --- |
| **Personal** | A journal companion, a fitness coach that tracks every personal record, a language tutor that drills words you keep missing |
| **Creative** | A writing partner that tracks your characters and arcs, a tabletop game master who remembers every NPC, a songwriting collaborator |
| **Business** | A marketing brief writer in your brand voice, a contract reviewer against your legal checklist, a month-end close runbook, an executive coach |
| **Software** | A code coach, an architecture diagram reviewer, a release-notes generator from merged pull requests |

If you're unsure where to start, ask Smithy to [look through your session logs](approaches.md#from-session-logs) for instructions and corrections you keep repeating.

## Built for Teams and Sharing

A team using **BMad Method** for software delivery might ask Smithy to [build a release notes skill](build-your-first-skill.md) from its editorial guidelines. With Toolsmith, the team can test it on past releases and share it across projects.

- Let teams tailor output paths, rules, or templates in their own project without forking your skill. See [Make a Skill Customizable](make-a-skill-customizable.md).
- Package one skill or several as a BMad module so `bmad` sets it up, recommends it, and checks its Git source for updates. See [Modules and Registration](modules.md).
- Validate skills and modules before sharing so broken paths, bad metadata, or missing records are caught early. See [Work on an Existing Skill](modes.md).
- Ask [BMad Eval](bmad-eval.md) to check whether a team setting changes behavior before editing the skill. Use `bmad-customize` to apply the setting.

## Install Toolsmith

Toolsmith requires **Core Tools**. **BMad Method is optional.** You can start in a writing folder, a team workspace or a software project.

Check the [prerequisites](../start/install-bmad.md#prerequisites), then run these commands in your chosen folder. Skip the first command if you already have Core Tools 7.3.1 or later.

```bash
npx skills add bmad-code-org/BMAD-METHOD/skills/core-tools --skill '*'
npx skills add bmad-code-org/BMAD-METHOD/skills/toolsmith --skill '*'
```

Open your AI tool in that folder and ask `bmad` to run `bmad setup`. If you already have a configured project, use `bmad setup toolsmith`.

**Upgrading from the two-skill release?** Copy any old `.eval-results` to a private folder outside the installation before replacing skills. Update Core Tools and Toolsmith together. An update limited to existing folders can miss `bmad-optimize`. Run the Toolsmith install command above to add missing skills, rerun `bmad setup toolsmith` and [check your Eval defaults](bmad-eval.md).

## Start with one skill

If you already have a working skill or prompt, ask `bmad-eval` to test it directly. If you already know what to improve, ask `bmad-optimize` to try a bounded experiment. Optimize uses Eval for measurement. You can also ask Smithy to take a project through all three steps.

## Talk to Smithy

Call Smithy with `/bmad-toolsmith` in tools that support slash commands (such as Claude Code), or speak to him directly in plain English in any tool. You do not need to memorize commands, shapes, or modes ahead of time. Ask `"Smithy, what can you help me with?"` anytime for a short overview.

:::note[Ways to start]
```text
/bmad-toolsmith Build an interview coach that uses the job description, asks one question at a time and gives me feedback after each answer.
```

```text
Hey Smithy, look at my recent sessions and propose a skill for the review checks I keep asking for.
```

```text
Hey Smithy, review my custom skill at skills/acme-release-notes and tell me what to tighten up.
```
:::

## How Smithy Builds a Skill

Tell Smithy as much as you like in one message. Describe what you do today, where you get stuck and what a great result looks like. Paste an old prompt or show him a recent example you had to correct. A rough idea is enough to get started.

Is it just for you, for your team or for people who’ll install it elsewhere? A personal skill can rely on your project rules. When others will install it, Smithy recommends a [cleanroom](bmad-eval.md#what-makes-a-room-clean) to catch dependencies they won't have.

![How Smithy builds a skill](/diagrams/toolsmith-build-path.svg)

Suppose you want a skill that coaches volunteers through a film screening. A popular festival kit has a useful handoff card and a projectionist's tiny guide lists the settings for each venue. The festival kit also recommends playing the newest file. Your archive move reset every file date, so the booking code decides which cut to show. Smithy reads the sources, checks them against your rules and explains what to keep and why.

The result might be one skill with a short venue table. If other cinemas use BMad, Smithy will suggest [registering it as a module](modules.md). A volunteer can then ask BMad “How do I hand off a screening?” and find the skill without knowing its name. If each cinema keeps its venue table somewhere different, setup can ask for that path once.

In a [Ghost Eval](bmad-eval.md#ghost-evals), Smithy can play a first-time volunteer who changes venues halfway through. Does the final booth card still show the old projector settings? If so, Smithy fixes the draft and tries again in a fresh session. You see the sources, the changes and what actually ran.

## Tailoring Smithy

Say “use local sources only” or “draft only, skip trials” for one build. To make a preference stick, ask `bmad-customize` to set `workflow.research` to `local only` or `workflow.testing` to `offer only` for `bmad-toolsmith`. [Eval settings](../reference/eval-format.md#project-settings) control where sessions run and which models to use.

You can also customize output locations, review depth (`workflow.review`), reviewer (`workflow.review_model`) and standing authoring rules.

## In This Section

| Page | Read it when you want to |
| --- | --- |
| [Build Your First Skill](build-your-first-skill.md) | Walk through building one skill and growing it into a module |
| [Ways to Build a Skill](approaches.md) | Choose between lean builds, scaffolding, eval-driven loops, or mining session logs |
| [Shapes of a Skill](shapes.md) | See the kinds of skills, agents, document templates, and rendered workflows Smithy can build |
| [Work on an Existing Skill](modes.md) | Edit, convert, review, cut, package, or validate a skill |
| [Write a Good Skill](write-a-good-skill.md) | Learn the authoring standard Smithy writes to and reviews against |
| [Subagent Patterns](subagent-patterns.md) | Spread heavy skill work across parallel subagents |
| [Make a Skill Customizable](make-a-skill-customizable.md) | Let teams adapt your skill without forking it |
| [Agents with Memory](agents-with-memory.md) | Build an agent that keeps persistent memory between sessions |
| [Modules and Registration](modules.md) | Decide how skills register and organize inside BMad modules |
| [Distribute Your Module](distribute-your-module.md) | Publish a module from a Git repository for others to install |
| [Migrate an Old Module](migrate-an-old-module.md) | Bring an older `module.yaml` module to the current format |
| [BMad Eval](bmad-eval.md) | Test fixed inputs, live workflows and skill routing with `bmad-eval` |
| [BMad Optimize](bmad-optimize.md) | Experiment with changes to instructions, cost and routing |

For exact file schemas, see [Module Files](../reference/module-files.md) and [Eval Format](../reference/eval-format.md).
