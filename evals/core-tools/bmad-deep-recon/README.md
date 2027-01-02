# Evaluating Deep Recon

Measure selection, the interaction, research quality and the handoff separately. A useful chat answer can disappear from a saved report.

## Test selection

Run `triggers.json` with `bmad-eval` on at least two models in fresh sessions. For competing routes use `evals/suites/deep-recon-boundaries/trigger-matrix.json`. Contrast framing a research question with drafting a prompt for another tool. Include the billing caller list, small CSV reconciliations, repeat investigations and a request to condense an existing report. Record inspection separately from selection. Report inconclusive trials, misses and unexpected selections.

## Play the conversation

Use `gauntlet.json` with the Ghost Eval driver and an interactive session. Stage the current skill, BMad project setup and Distill. Keep the ghost, rubric and other trials private. Record the original question, clarifications, approval, final answer, files and Distill invocation. For non-code research also record the notes offer and the user's response.

Answer naturally without revealing the whole brief at once. Count interview questions separately from the proposal, approval and notes handoff. A typical interview takes three or four questions. Check whether a clear brief shortened the interview or a new clue justified another question.

Track which reply changed a follow-up and which evidence would distinguish the three proposed angles. Check that the investigation follows the approved focus. Fixed cases that tell the assistant to proceed early exercise the shortcut separately.

- For `code-handoff` clone `files/codebase/jobqueue.bundle` into `target-repo` before starting. Check HEAD is `4eda38ba1684ca99fc29044e0b4179f020e3052f`. Check the strict age boundary, nonterminal state and both terminal guards. Existing tests cover retries and a normal worker run. They do not run a worker on an evicted ID.
- For `web-handoff` let the user resolve the ambiguous term. Check whether the cited deployments test the stated comparison, what the strongest counterexample changes and which proposal is the assistant's own. Inspect search queries for the private codename. Save the sources and dates.

For comparisons, record where the interactions diverge. Different clarifications may change the question. To compare research alone, replay the same settled question, source boundaries and output request. For a direct baseline verify the skill is absent. Keep tools and delegation permissions equal.

## Check what reached the reader

1. Freeze the transcript and files. Assess the conversation before opening the report.
2. Give a fresh reader just the HTML. Ask what was found, when it holds, where to check it and what to try next. Record the answer before revealing the chat or rubric.
3. Check that the report opens offline. Verify links, figures and key claims against the original evidence. For Git, inspect the cited revisions in a separate clone of the bundle.
4. Compare the report with chat and any worker findings. Separate deliberate exclusions or overturned evidence from losses. Expect an automatic note for code, including unattended runs. For other research expect one only by request. Read the note without images, explain the key relationships and exceptions, then check them against the cited visuals in the intact HTML.
5. Report the dimensions in `rubric.json` separately. Count turns, restarts, elapsed time and tokens across the lead and workers, with cached input shown separately. Mark missing telemetry as unknown.

Use `cases.json` for fixed replays. Contrast the missing purpose in `frame-before-research` with the supplied on-call goal in `codebase-read-only-target`. Repeat a vague opening with different goals and check that the proposed questions and evidence change. `codebase-refresh` tests a dependency change behind an unchanged worker. The older Markdown fixtures test whether an update preserves the original evidence. Headless cases check the saved output and closing JSON. They cannot measure the value of steering the conversation.
