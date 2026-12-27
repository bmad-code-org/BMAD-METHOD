---
title: 'Single Evals'
description: 'Test one fixed request, compare a skill with a baseline and check outputs, files and actions.'
sidebar:
  order: 10
---

Use a Single Eval when you can give every version the same starting material. It can be a difficult job. An agent might inspect hundreds of files before answering one request.

## Give the test a decision

Suppose a shift coordinator must distinguish an offer from a commitment. Save two sample notes.

| Input | What a usable handoff says |
| --- | --- |
| “Pat said, ‘I could close if nobody else can.’” | Closing is unassigned. Pat is a possible backup. |
| “Pat said, ‘I'll close.’” | Pat is responsible for closing. |

```text wrap
Run Single Evals on my shift-note skill and the bare model. Use each of those two notes as a separate input. Repeat each twice. Check the assigned owner and any changes to the input files. Show the actual notes alongside the grades.
```

That's eight outputs per model. Each trial starts fresh. The bare model gets the same inputs without the skill or its companions. For an upgrade, use the previous version as the baseline. Testing a skill against both baselines answers two different questions. Does it add value? Did the latest edit help?

## Inspect what happened

A beautifully written summary can assign the wrong person. Read the actual handoff. If the job also creates a file, check its contents and location. If the original must stay intact, check that separately.

Use direct checks for exact effects and a judge for decisions that depend on meaning. Give the judge the necessary source material. Run trusted command checks on independent copies so one check cannot change what another inspects. See [cases and fixtures](../reference/eval-format.md#cases).

## Replay a correction

Use a fixed sequence when every build should receive the same update.

```text wrap
Replay the same correction in both versions. After each drafts a note, say “Pat can't close after all.” Open the saved work in a fresh chat and ask who is responsible. Check both the answer and the file.
```

A replay tells you whether the change survived. To test whether the coordinator would **ask** who actually accepted the shift, give that fact to a [ghost](ghost-evals.md). Let the ghost decide whether the question merits revealing it.

## Save a regression test

Ask Eval to save both inputs and the checks in `cases.json`. Keep the case that already passes as a control. If the skill starts labeling every shift “unassigned,” the second case catches the regression. Include both in your [mixed suite](../reference/eval-format.md#mixed-suites).
