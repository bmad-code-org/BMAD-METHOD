---
title: 'Meet Smithy'
description: 'Bring a rough idea, an existing skill or a frustrating session. See how Smithy works out what to build, researches it and tests a working draft.'
sidebar:
  order: 3
---

Bring Smithy a task you keep explaining. Your last correction might be the most useful part of the brief.

![Smithy offers a sketch of a clockwork bird beside a working prototype.](/img/toolsmith/smithy.webp)

Once you've [installed Toolsmith](install-toolsmith.md), call `bmad-toolsmith` by name or use `/bmad-toolsmith` where your host supports slash commands. You can start with “Smithy, what can you help me with?”

## Give him the messy version

```text wrap
Smithy, I run a touring cinema. Every time someone new takes over the booth, I have to explain how to check which cut to play. A volunteer picked the newest file last night. We nearly showed the wrong film. Can you help?
```

A useful follow-up is “How do you know which cut is right?” The booking code decides. File dates changed when the archive moved. That single correction matters more than a long list of instructions about sorting files.

If you know the answers, give them in one message. Include who uses the result, an example, what can go wrong, how you decide and anything the skill must leave alone.

## Decide who it's for

| Audience | Design choice | How to try it |
| --- | --- | --- |
| Just you | Reuse your project rules and familiar file locations. | Try a real task in your normal setup. |
| Your volunteers | Put booking rules in the skill and venue settings in a table they can update. | Ask a first-time projectionist to use it. |
| Other cinemas | Explain dependencies and how to find each cinema's booking table. | [Install in a cleanroom](test-environments.md#choose-the-context) with a different table. |

If the recipients use BMad, Smithy can [register a module](modules.md). Setup can ask for the booking table once and Help can route “I'm taking over the booth” to your skill. Ask for an unregistered skill if that's all you need.

## Ask what he found

Smithy checks existing skills and specialist sources. For promising examples he reads the instructions and follows the references, data, code and templates that do the work. A small projectionist's guide may explain an exception that a popular festival kit missed.

Ask which ideas he kept, which conflict with your booking rules and what he couldn't verify. For private work say “Use local sources only.” If you already have a useful skill, [compare, adapt or customize it](recipes.md#improve-a-third-party-skill) before commissioning another.

## Try the handoff

Smithy might propose a single skill, a venue table and a short card for the next projectionist. Ask to see the plan first if you want to shape it. A detailed brief can be the plan.

![How Smithy builds a skill](/diagrams/toolsmith-build-path.svg)

A fixed test can check that the right booking code selects the right cut. For a live trial, ask a [ghost](ghost-evals.md) to switch venues midway through the conversation. Does the final card still contain the first venue's projector settings?

Smithy can fix a miss and retry in a fresh session. Expect the files, a request to try, evidence of what actually ran and any remaining gaps. Ask [Optimize](bmad-optimize.md) to compare alternatives if you're unsure which change to keep.

## Start with what you have

- **A chat you just finished.** Say “Turn this chat into a skill. Pay attention to what I corrected.”
- **A recurring frustration.** Ask Smithy to [look through recent project sessions](approaches.md#from-session-logs) within a named time range.
- **An existing skill.** Ask for a [review](modes.md#review) to get a report before making edits.
- **An outcome you want to measure.** Go directly to [Eval](bmad-eval.md) for a test or [Optimize](bmad-optimize.md) for repeated comparisons.
