---
title: 'BMad Optimize'
description: 'Test small changes to an agent, skill or prompt, compare the tradeoffs and keep a patch only when the evidence supports it.'
sidebar:
  order: 14
---

Ask `bmad-optimize` to try a change when you know the outcome you want but are unsure how to get there. You can also ask [Smithy](toolsmith.md) for `OPTIMIZE`. You can start with an ordinary prompt, a workflow or an agent.

```text
Our shift notes turn volunteers' offers into assignments. Try two ways to fix that. Keep the notes under 100 words. Test both against the original and leave the source alone.
```

## Agree on what counts

“Faster” can describe response time or how quickly a person gets what they need. Unless you’ve already specified what to preserve, Optimize asks what would make a faster result unusable. An abandoned interview can be very short. Ask which early results would change the next round or end the experiment.

One person says “I could close tonight.” Another says “I'll close.” A shorter note that names both as owners would make the result worse. Keep both cases in the comparison. Include any limits on trials or spending in your request. If you want to review a proposed change before Optimize saves a copy, say so.

Optimize uses [BMad Eval](bmad-eval.md) for the test definitions, sessions and grading. Each proposed edit gets a copy. The baseline includes uncommitted changes. Bring existing results to skip reruns when the conditions and criteria still match. Two alternatives and a baseline across two examples and two repeats mean 12 attempts for one model, plus any independent confirmation.

## Choose an approach

| Request | Experiment |
| --- | --- |
| “Keep trying until it stops improving.” | **Hill climbing** uses the best supported version as the starting point for the next change. |
| “Which rules or scripts can I drop?” | **Ablation** removes one piece at a time and tests the behavior it protects. |
| “Our planner keeps answering quote requests.” | **Trigger tuning** compares the same near misses alone and with competing skills installed. |
| “Keep the interview short.” | **Ghost Evals** compare the effort different people spend reaching the same outcome in live sessions. |

For example, ask whether volunteers can install the shift skill without a separate inventory tool. Optimize checks who calls it, then compares a copy that reads the note directly with the original. A simpler install can still take longer to run.

For a higher-stakes change, keep some examples out of the iteration loop. For the shift note, try a fresh conversation where one person volunteers and another later accepts. If you use that example to revise the prompt, reserve a new one for confirmation.

Include the cost of driving conversations and judging the results when you set a budget. Stop when the goal is met, further changes stop helping or the budget runs out.

## Review the result

Expect the recommendation, trial evidence, rejected attempts, uncertainty, cost when known and a diff you can review. You may learn that the original works best. A new scorecard starts a fresh comparison. Optimize applies a patch only on request. It checks for edits since the experiment started and preserves intervening work.

Use `bmad-customize` to save your default `objective`, `guardrails`, `workspace`, `review` style and `reports_folder` under `[workflow]` in `_bmad/custom/bmad-optimize.toml` or its personal `.user.toml` counterpart. The default limits are three `rounds` and a `stall_limit` of two rounds. Session and model preferences live in [Eval settings](../reference/eval-format.md#project-settings).
