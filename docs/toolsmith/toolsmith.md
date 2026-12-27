---
title: 'BMad Toolsmith'
description: 'Build skills that guide a whole session, resume from a draft or work together. Test real conversations with simulated users and measure which changes help.'
sidebar:
  order: 1
---

A skill can do one thing well and take three sessions to do it.

![Smithy tries a prototype with two simulated users in his workshop.](/img/toolsmith/workshop.webp)

**BMad Toolsmith** helps you build, test and improve skills that guide a whole conversation, pick up where you left off tomorrow or work together as part of a larger system. It works in any field. BMad Method is optional.

Spend a quiet afternoon above Saturn with [Holodeck Simulator](built-with-toolsmith.md#holodeck-simulator) or direct a train that scatters stars with [Blender Cinematographer](built-with-toolsmith.md#blender-cinematographer). Both projects share how they built and tested their skills with Smithy.

## You can test every step and still miss the problem

Take [BMad Method's product manager](../plan/write-a-prd.md). You start with a rough idea for a ticketing app. Halfway through the interview, you decide ticket transfers can wait until the second release. You resume from the saved draft the next day. When the [architect](../plan/design-ux-and-architecture.md) starts designing the first release, are ticket transfers back in scope?

You could split that workflow into a dozen tiny skills and have a skill builder generate a hundred passing tests. If every test of the architect starts with a brief that puts ticket transfers in the second release, **the test writer just did the handoff.**

For a one-shot task like converting a spreadsheet to JSON, [Single Evals](bmad-eval.md#single-evals) can check the result precisely. [Trigger Evals](bmad-eval.md#trigger-evals) tell you which skill answers when several are installed. For the planning workflow, you need to know whether you'll have to argue the same decision all over again tomorrow.

## Send in the ghosts

In [Ghost Evals](ghost-evals.md), simulated users drive fresh, interactive sessions. They respond to what the agent actually says, change their minds and challenge assumptions. Ask Smithy to follow a decision all the way through.

```text wrap
Smithy, send in the ghosts. Have a venue manager ask for a ticketing app, then defer ticket transfers to the second release midway through planning. Resume in a fresh chat from the saved draft. Give the architect the finished plan without any hints. Show me where the decision held up or got lost.
```

[BMad Optimize](bmad-optimize.md) then tries changes on copies and compares the results. Did the decision survive the handoff? Did the fix make every other user sit through six more questions? You get the conversations, the work each version produced and a recommendation you can check for yourself.

What if the manager never mentions a critical requirement? See [how two planners handle the same interview](ghost-evals.md#send-in-the-ghosts) when the manager knows something they need to ask about.

[Install Toolsmith](install-toolsmith.md) and [meet Smithy](meet-smithy.md), or [try an experiment](recipes.md) on a skill you already use.

## From an idea to a tested skill

**Analyze → Plan → Build → Test → Optimize.** Smithy handles the first three stages and can bring in Eval and Optimize. Bring a prompt you keep retyping, a skill you already use or a conversation where you had to step in.

| Stage | What you might ask | Who helps |
| --- | --- | --- |
| Analyze | “What do I keep correcting in my planning sessions? Has someone already built a good solution?” | **Smithy** (`bmad-toolsmith`) looks for patterns and researches existing work. |
| Plan | “How should this work for a first-time organizer and an experienced venue manager?” | Smithy helps you decide what the skill should ask, discover and deliver. |
| Build | “Turn that into a reusable planning skill for my team.” | Smithy builds a working draft and tries it on a realistic task. |
| Test | “Would it uncover a requirement the organizer forgot to mention?” | [BMad Eval](bmad-eval.md) (`bmad-eval`) runs the conversations and shows what made it into the plan. |
| Optimize | “Can we catch more missing requirements without making every interview longer?” | [BMad Optimize](bmad-optimize.md) (`bmad-optimize`) compares changes on copies and shows the evidence and proposed edits. |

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

[Install Core Tools and all three Toolsmith skills](install-toolsmith.md), then ask `bmad` to set up the module. **Upgrading from the CLI?** [Finish interrupted runs and preserve their evidence](install-toolsmith.md#upgrading-an-existing-installation) before replacing the old runner.

## Start with one skill

Have a skill, agent, prompt or workflow already? Ask [BMad Eval](bmad-eval.md) to test it directly. If you know what to improve, ask [BMad Optimize](bmad-optimize.md) to try a bounded experiment. Optimize uses Eval for measurement.

## Talk to Smithy

[Meet Smithy](meet-smithy.md) or start with `/bmad-toolsmith` where slash commands are supported. Describe what you do today, who needs it and where it goes wrong. A rough idea is enough.

```text wrap
Smithy, look through my chats in this project from the last two weeks. Find the instructions I keep repeating and the places I keep correcting you. Suggest one skill worth building.
```

## How Smithy Builds a Skill

Smithy checks what already exists, reads relevant sources and proposes the simplest design that fits. He tries a working draft on a realistic task, fixes observed problems and retests. [Follow a touring cinema's first draft](meet-smithy.md#try-the-handoff) or [build your first skill](build-your-first-skill.md).

## Tailoring Smithy

Say “use local sources only” or “draft only, skip trials” for one build. To make a preference stick, ask `bmad-customize` to set `workflow.research` to `local only` or `workflow.testing` to `offer only` for `bmad-toolsmith`. [Eval settings](../reference/eval-format.md#project-settings) control where sessions run and which models to use.

You can also customize output locations, review depth (`workflow.review`), reviewer (`workflow.review_model`) and standing authoring rules.

## In This Section

| I want to | Start here |
| --- | --- |
| Explore real skills and the tests behind them | [Built with Toolsmith](built-with-toolsmith.md) |
| Build something people will find and use | [Ways to build](approaches.md), [skill shapes](shapes.md) and [module registration](modules.md) |
| Improve a skill I already have | [Existing skills](modes.md) and [experiments to try](recipes.md) |
| Test a conversation across models | [Design a gauntlet](gauntlets.md) and [interpret the results](grading.md) |
| Make a skill smaller or more reliable | [Ablation](ablation.md) and [hill climbing](hill-climbing.md) |
| See the tradeoffs in a real comparison | [How Toolsmith tested itself](case-study.md) |

For file formats, see [Module Files](../reference/module-files.md) and [Eval Format](../reference/eval-format.md).
