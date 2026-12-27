# Try a change worth measuring

Use `{workflow.objective}` and `{workflow.guardrails}` where useful. Choose an observable gain and a regression that rules it out. A new scorecard starts a new comparison.

Work within the user's cap, counting the baseline, candidates and confirmation. Include driving and judging in cost estimates. Reserve fresh examples and budget for confirmation before tuning. If they won’t fit, explain what can be learned and leave the winner open. Default to at most `{workflow.rounds}` rounds, stopping after `{workflow.stall_limit}` without improvement.

Preserve the full working copy including local edits. Use `{workflow.workspace}` for disposable copies. Measure the original or reuse comparable evidence. Start each change from the best verified version and test one explanation at a time.

Invoke the `bmad-eval` skill for matched trials, including Ghost Evals for adaptive conversations. Return here after each batch. Check the actual actions and artifacts for both the gain and protected behavior. Keep the incumbent on inconclusive evidence.

Stop at the goal, budget or stall limit. Confirm a consequential winner against the original on unseen examples or label it provisional. Repeat close calls within budget. Treat small samples as directional.

Follow `{workflow.review}`. Show the evidence, rejected attempts, uncertainty and a diff against the original or why to keep it. Apply only when requested. Recheck the base first, preserve intervening edits and verify the result. Invoke the `bmad-customize` skill to save durable preferences.
