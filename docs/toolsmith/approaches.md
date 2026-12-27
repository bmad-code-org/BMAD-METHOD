---
title: 'Ways to Build a Skill'
description: 'The approaches Smithy offers: lean builds (with an optional starter scaffold), the iterative eval loop, and building a skill from session logs.'
sidebar:
  order: 5
---

Smithy starts with your brief and fills in missing decisions. Most requests use the lean approach. You can also ask for experiments, starter files or a skill based on past sessions.

| Approach | What happens | Choose it when |
| --- | --- | --- |
| Lean *(default)* | Smithy researches the job, writes the skill and tries a realistic task in a fresh session. | You want a working skill. Ask for `SCAFFOLD` for starter files instead. |
| The eval loop | Smithy uses `bmad-eval` for measurements and `bmad-optimize` for repeated comparisons. | You want to improve an interaction, protect against regressions or tune triggers. |
| From session logs | Smithy mines your past chat logs for repeated requests and corrections, then proposes a skill. | You want to capture workflows you already do by hand. |

## Lean

Smithy looks for widely used skills, specialist projects and original documentation. For promising matches he reads the whole skill, including its references, data, templates and code. In a large collection he focuses on the relevant skills and their dependencies. He uses generic public search terms and keeps your private examples local.

```text
Build me a skill that writes release notes from the pull requests merged since the last tag.
```

Smithy tries the draft with [BMad Eval](bmad-eval.md). A fixed set of pull requests calls for a Single Eval. An interview with a release manager calls for a Ghost Eval. Smithy checks the actual notes, fixes observed failures and retests. If the host cannot run the trial, he tells you what remains unverified. Ask for the eval loop when you want to compare competing approaches.

### Scaffold

Ask Smithy to scaffold a skill outside active installs. `check_skill.py --draft` accepts marked `[TODO:]` prose and reports `ready: false`. Fill the gaps and run the normal checks before installing.

## The Eval Loop

For interviews, coaching and facilitation, Smithy defaults to [Ghost Evals](bmad-eval.md#ghost-evals). Compare two builds with the same simulated users, starting conditions and models. Let each person react to the replies. [Replaying identical follow-ups](ghost-evals.md#the-test-gave-away-the-answer) can hide the difference between a good interviewer and one that relies on the user to fill every gap.

For fixed inputs such as file transforms or structured extraction, use [Single Evals](bmad-eval.md). This diagram and example show a comparison with the bare model.

```text
Build it with an eval loop. Here are three real requests it should handle.
```

For fixed cases, `bmad-eval` uses your brief, the skill and real examples. You can ask it to update `cases.json` and run the new cases together.

Calibrate on the first outputs. Keep easy tests for important obligations. Agree on the decision, compare one change at a time on matched cases and reserve fresh examples for the final check. When the bare model catches up, reassess what the skill saves its users.

For iterative changes Smithy passes your goal and any limits to [BMad Optimize](bmad-optimize.md). To tune discovery, test the real description on likely requests and near misses, then check whether competing skills lose legitimate work.

![The eval loop](/diagrams/toolsmith-eval-loop.svg)

## From Session Logs

Give Smithy a project and a time range. He looks for sessions the host makes available, checks the dates of the relevant turns and reads corrections alongside the actions that led to them. You can supply transcripts yourself. He leaves the originals unchanged and flags gaps in the history.

```text
Smithy, look through the last two weeks of chats in this project. What do I keep explaining that we could turn into a skill?
```

Smithy ranks ideas by the evidence, keeps private details out of examples and saves the shortlist only on request. He may suggest changing a setting, editing a skill you own or reporting a gap to its maintainer. Pick a proposal to build or bring your own idea.

For example, the [Holodeck Simulator build story](https://github.com/bmad-code-org/bmad-holodeck-simulator/blob/main/docs/built-with-toolsmith.md#the-best-feature-request-came-after-the-game-was-over) shows how to read feedback on a comic. Missing scenes were a flaw. Adding period ads was a new idea. A reader who declines the ads should still get the whole story.

:::tip[Keep repeating yourself?]
You do not need archived logs to capture a workflow you repeat by hand. Tell Smithy `"turn this chat into a skill"` or `"I keep pasting this prompt"`, and he mines the current conversation first.
:::
