---
title: 'Ablation'
description: 'Remove a rule, reference, script or dependency in a copy and measure what changes before deciding whether to keep it.'
sidebar:
  order: 17
---

Before cutting a paragraph, ask what would go wrong if it disappeared. An **ablation** tests that prediction by removing one thing and comparing the result with the original.

![Tweezers lift a pin from the separated parts of a brass bird.](/img/toolsmith/ablation.webp)

## Choose the burden to reduce

A shorter prompt can cost the user an extra interview. A smaller installation can take longer to run. Choose the cost that matters and name the behavior to protect.

```text wrap
My shift-note skill ships an inventory script. Find out who calls it. In a copy, try reading the relevant notes directly. Compare installation requirements, tool calls and elapsed time. Preserve ownership, source line numbers and privacy. Leave the original alone.
```

Use Smithy's [Cut](modes.md#cut) when you already want shorter prose. Use Optimize when you need evidence about which parts earn their place.

## Choose a test that could prove you wrong

| What you might remove | What to test |
| --- | --- |
| A worked example | Give a new example that requires the same judgment in different words. |
| A mandatory interview question | Try one person who gave the answer early and one who never mentioned it. |
| A reference loaded every time | Move it behind a relevant request. Check whether the skill still finds it. |
| A helper script | Trace its callers. Try native tools or temporary code on representative inputs and check any automated consumer directly. |

An ordinary meeting note might look the same either way. Include one with “I could close” followed by a different person saying “I'll close.” Check that the note names the person who committed.

For a creative example, [Blender Cinematographer's author proposes removing a question](https://github.com/bmad-code-org/bmad-blender-cinematographer/blob/main/docs/built-with-toolsmith.md#what-id-try-with-bmad-optimize-next) that invites a personal detail. Does the director still find the right ending for a beginner? Does someone who already knows the ending get there faster?

## Decide what to keep

If a nightly job calls the script and expects stable JSON and a specific exit status, preserve that interface. You might still remove the requirement to run it in every chat. When several cuts look safe separately, test them together. Two examples might each have been covering for the other.

Ask for the original, the candidate, the exact differences in behavior and the evidence for every claimed saving. “One fewer dependency” is a valid result. A claim about runtime needs timings. See [what happened when Toolsmith tested its own advice](case-study.md).
