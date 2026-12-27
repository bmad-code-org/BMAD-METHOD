---
title: 'Hill Climbing'
description: 'Try one change at a time, keep the best supported version and check it on a fresh task before adopting it.'
sidebar:
  order: 16
---

“Make my interviewer faster” is easy. Stop asking questions. The hard part is helping someone finish sooner **with a plan they can still use**.

![A path reaches a nearby summit while a higher peak stands across the valley.](/img/toolsmith/hill-climbing.webp)

Hill climbing starts each round from the strongest version you've found so far. It works well when you can recognize a small improvement and rule out a harmful shortcut.

## Define a win

```text wrap
Hill climb my venue planner for up to three rounds. Reduce questions the organizer has to answer twice. Protect the offline entry requirement and the final handoff. Keep a fresh venue for confirmation. Show the diff without changing my source.
```

Count questions that ask for information the person already supplied. Check whether the planner uses the correction, even if it never asks twice. End the trial when the person has a usable plan or gives up. A short abandoned interview is a failure.

## Follow a round

[Optimize](bmad-optimize.md) asks [Eval](bmad-eval.md) to compare each candidate with the best verified version. Keep the same opening, private roles, models and grading rules. Let the conversations diverge.

Here's an illustrative experiment.

| Version | Repeated questions | What happened | Decision |
| --- | --- | --- | --- |
| Original | 3 | All decisions reached the handoff. | Baseline |
| Ask everything up front | 0 | The organizer gave up halfway through the form. | Reject |
| Ask only about gaps in the brief | 1 | The organizer finished and the door crew got the offline plan. | Keep for the next round |
| Remove the final review | 0 | A late correction disappeared from the handoff. | Keep the previous version |

The last experiment starts from the version that asked about gaps. If the result is close, repeat it. If you change the scoring rules, start a fresh comparison.

## Know when to stop

Optimize defaults to at most three rounds and stops after two rounds without improvement. You can set a smaller limit, an expense budget or a clear goal. Reserve time for a final check before you spend the budget on experiments.

A sequence of small edits can stall. If every shorter interview misses something, try a different design in a separate comparison. For example, start from a draft the user can correct instead of opening with an interview.

## Check a fresh situation

Compare the best candidate against the original on a new venue. This time the ticket desk has excellent connectivity, but guests arrive separately on a group ticket. Can the planner discover that problem?

If the fresh result contradicts the original gains, keep the change provisional. Once you use that example to tune the skill, reserve another for confirmation. Ask to see the failed alternatives as well as the recommended diff.
