---
title: 'Ways to Build a Skill'
description: 'The approaches Smithy offers: lean builds (with an optional starter scaffold), the iterative eval loop, and building a skill from session logs.'
sidebar:
  order: 3
---

An approach is the path Smithy takes from an idea to a finished skill. Every approach starts with discovery and one execution plan confirmed in chat, and ends with validation and hand-off unless noted below. Smithy proposes an approach in the execution plan: lean is the default, and you can request the eval loop, a starter scaffold, or session-log mining up front.

| Approach | What happens | Choose it when |
| --- | --- | --- |
| Lean *(default)* | Smithy writes the smallest skill directly, tries it on one real input, runs deterministic and craft checks, and ships it. Includes a `SCAFFOLD` option for starter `[TODO:]` files. | You want a working skill quickly and will judge it by using it, or want starter files to write yourself. |
| The eval loop | Smithy delegates case design to `bmad-eval` to align on what matters across every file, calibrates the rubric on first-run outputs, benchmarks against the bare model, refines one change per round, and optionally optimizes triggers. | You want measured proof against the bare model, regression protection, or held-out trigger tuning. |
| From session logs | Smithy mines your past chat logs for repeated requests and corrections, then proposes a skill. | You want to capture workflows you already do by hand. |

## Lean

Smithy agrees scope once, writes the files and tries a real request plus a boundary case when available. Ask to see drafts along the way if you want coaching.

```text
Build me a skill that writes release notes from the pull requests merged since the last tag.
```

You get a working, validated skill checked against the authoring standard, with a one-time offer at hand-off for a review (`low`, `medium`, or `high`) or a `bmad-eval` conversation to decide whether triggers, a bare-model baseline, or key failure cases are worth measuring. If you have no real input to test yet, Smithy notes clearly that the skill has not been run.

### Scaffold

Ask Smithy to scaffold a skill outside active installs. `check_skill.py --draft` accepts marked `[TODO:]` prose and reports `ready: false`. Fill the gaps and run the normal checks before installing.

## The Eval Loop

Choose the eval loop when you want measured proof across models, regression protection, or held-out trigger tuning. Objective jobs such as file transforms, structured extraction, generated code, or fixed procedures pair deterministic Tier-0 checks with atomic rubrics; open-ended writing, coaching, and facilitation skills fit the loop too, using `state_prefix` mid-flow snapshots, criterion-anchored cross-family rubrics, and blind position-swapped A/B comparisons (see [Eval Runner](bmad-eval.md)).

```text
Build it with an eval loop. Here are three real requests it should handle.
```

Smithy delegates case design to `bmad-eval`: it reads every file of the skill (or starts from your approved plan and real traces when working cases-first), aligns with you on what actually matters, and confirms a compact coverage list before writing `cases.json`.

Calibrate on the first outputs. Keep easy tests for important obligations. Agree on the decision, compare one change at a time on matched cases and reserve fresh examples for the final check. When the bare model catches up, reassess what the skill saves its users.

Once output quality passes, Smithy can align with you on real user phrasings and near-miss boundaries through `bmad-eval`, seed `triggers.json`, and optimize the trigger description on a held-out split so it fires reliably without overfitting. You review and approve the winning description before he applies it. You get the skill, its test cases saved under `evals/` at the repository root, and the benchmark report.

![The eval loop](/diagrams/toolsmith-eval-loop.svg)

## From Session Logs

Smithy reads your past agent sessions and proposes skills for workflows you keep doing manually, using the corrections you gave in those chats as the core instructions. Ask him in plain English (or use code `LOGS`):

```text
Look at my sessions from the past few weeks and propose skills that would make my life easier.
```

Smithy ranks the candidate ideas strongest first, explaining what each skill would do and why the logs support it. Pick one and he builds it using the lean approach, or decline and he saves the shortlist to his reports folder. When your past corrections point to gaps in an existing skill rather than a brand-new job, he recommends editing that skill instead.

:::tip[Keep repeating yourself?]
You do not need archived logs to capture a workflow you repeat by hand. Tell Smithy `"turn this chat into a skill"` or `"I keep pasting this prompt"`, and he mines the current conversation first.
:::
