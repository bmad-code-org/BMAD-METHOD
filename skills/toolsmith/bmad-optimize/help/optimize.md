---
title: "BMad Optimize"
when: "Improve a skill, agent or prompt with a series of measured changes"
tags: [optimization, hill climbing, ablation, triggers, cost, experiments]
related: [bmad-eval/evals, bmad-eval/ghost-evals, toolsmith/modes-and-approaches]
---

# Try a change and check what it costs

Ask `bmad-optimize` to “Cut the interview short without losing dietary restrictions. Try two rounds, keep the source untouched and show me the diff.”

For a request like “make it faster,” Optimize asks what the result must preserve. Bring comparable results or ask Optimize to try changes on copies with Eval. State any limits or review points, such as “Show me the idea before saving a copy.” See what would stop the experiment early and budget for a final comparison on fresh examples.

Each round starts from the best verified version. Expect a diff against your working copy or evidence for keeping it. Adopting a patch is a separate choice.

Ask for **ablation** to see which instructions, scripts or dependencies you can drop. Optimize checks other callers and measures runtime separately from installation effort. Ask for **trigger tuning** when the wrong skill answers. For a single measurement use `bmad-eval`. For a change you already understand ask Smithy to edit the source.
