---
title: 'Experiments to Try'
description: 'Five copyable requests for improving an existing skill, comparing models, reducing cost, testing a handoff or running an overnight campaign.'
sidebar:
  order: 18
---

Pick a question you need answered. Replace the skill names, models and limits with yours. You can give any request to Smithy or go straight to the skill named in it.

## Improve a third-party skill

```text wrap
Smithy, review this installed interview skill. Trace a real request through all the files it uses. Show me what a setting could fix and what would require a source change. Preserve the original. Try a copy that handles corrections without making the user repeat their brief.
```

A [review](modes.md#review) gives you a report. Ask for a conversion when the issue is portability, or use `bmad-customize` if the skill exposes the choice. Before adopting a fork, test an ordinary request and the correction that motivated the change. Check maintenance and license obligations before distributing it.

## Compare models fairly

```text wrap
BMad Eval, run our interview gauntlet on the two subject models we have available. Keep the driver, judge, brief and tools the same. Try each ghost twice on each model. Show where the conversations first diverge and compare the resulting plans. Report unavailable capabilities separately.
```

Two ghosts, one scenario, one build and two repetitions on two models give eight subject sessions. If one model lacks a tool, report the effect of that environment. A test of the fallback tells you little about performance with the tool available.

## Reduce token use

```text wrap
BMad Optimize, try moving the specialist rules into an on-demand reference. Measure token usage on short and complex requests. Check that a rare exception still reaches the right answer and count extra file reads and follow-up questions.
```

Compare actual usage when the host reports it. Fewer words in the entry file can lead to more reading later. Ask for an [ablation](ablation.md) if you suspect a rule can go altogether.

## Test a handoff across sessions

```text wrap
Send in the ghosts. Have a venue manager defer ticket transfers until release two. Pause after the planner has saved the decision. Resume from that draft in a fresh chat and finish the plan. Give only the normal handoff to the architect. Did ticket transfers get back into release one? Show me the earliest place the decision changed.
```

Keep a copy of the draft at the pause, the resumed plan and the architect's output. If the draft was already wrong, start with the planner. If the plan was right, investigate how the next agent used it.

## Run an overnight campaign

Start with a pilot to check that your host can keep sessions running and reopen them. A prompt alone cannot keep a sleeping computer awake or schedule a job.

```text wrap
Smithy, run the saved interview gauntlet against dev and the working copy. Use a beginner and a rushed expert on each of our two subject profiles. Use fresh interactive sessions, at most two at a time. Keep transcripts and deliverables private. If a version repeats questions, try one fix on a copy. Stop at 20 subject sessions total or after three hours, whichever comes first. Reserve four sessions for confirmation on a new scenario. Leave my source alone and give me a morning report, including incomplete work.
```

For one scenario and one repetition, the initial comparison uses eight sessions. Eight more can compare the best version with the proposed change. Four remain to compare two builds with one ghost on both models on the fresh scenario. Budget for the driver and judge separately if they run in their own sessions.

Ask one coordinator to publish the [portable results](grading.md#keep-evidence-you-can-reopen). After an interruption, check which sessions are still running before starting more. If confirmation did not fit, treat the recommendation as provisional.
