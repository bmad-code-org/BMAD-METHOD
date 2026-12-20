# Description optimization: the trigger-eval loop

This loop measures real skill triggering against a held-out test set and rewrites `SKILL.md`'s `description` until it fires on target queries and stays quiet on near misses, without overfitting to the test set.

The loop runs through the recorded harness via `run_triggers.py`, detecting a load when the staged skill's canary token appears in the output (load and read `references/harness.md` in full for canary detection).

## Step 1: ground the query set

When `triggers.json` does not exist yet, read the full skill folder, load and read `references/case-design.md` in full, and run its alignment conversation before drafting queries. Grounding positive user phrasings and adjacent boundaries with the user prevents an invented query set from repeating the current description's blind spots. Confirm the planned positive and negative themes before writing `triggers.json`.

Build about twenty near-miss queries, split roughly evenly between `should_trigger: true` and `should_trigger: false`. Make the negative queries share keywords, domain, and phrasing with the positive ones so they test real boundaries (for example, building a workflow versus debugging an existing one, or drafting a brief versus critiquing one). Vary surface form across casual speech, pasted errors, one-line asks, and multi-sentence context.

Each query is a `{query, should_trigger}` record:

```json
{ "query": "help me turn my deploy script into a reusable skill", "should_trigger": true }
{ "query": "my deploy script keeps failing on the rollback step", "should_trigger": false }
```

## Step 2: stratified 60/40 split

Split the queries into 60 percent train and 40 percent test, stratified so both halves preserve the positive/negative ratio. Stratifying prevents one half from missing false-positive near misses.

Fix the split once before Round 1 and never reshuffle between rounds, so a failing test query cannot migrate into train later. The improver sees only the train set; test queries, labels, and scores stay withheld.

## Step 3: measure real triggering

Run every query multiple times per round through `run_triggers.py` against the Step 5 trial copy because firing is probabilistic. A query's trigger rate is the fraction of completed runs that loaded the skill; rerun any failed attempt instead of scoring it. Convert each rate into a triggered verdict against the threshold (for example, more than half of completed runs loaded the skill), and score train and test separately while withholding test verdicts and scores from the improver.

## Step 4: improve from train failures, test blinded

Launch a fresh subagent as the blinded improver, passing only the current description, the prior attempted descriptions with why each fell short, the train queries with their `should_trigger` labels, and the train verdicts. Withhold every test query, test label, and test score so the improver cannot tune to the held-out set. If the host environment cannot launch isolated subagents, state explicitly in the report that running the improver in the main context breaks test blindness and weakens held-out generalization.

Passing prior attempts pushes the improver toward a structurally different boundary (by user intent, naming the adjacent skill for near misses, or moving a qualifier into the body) instead of oscillating between minor wording tweaks.

Keep every candidate within the host ceiling: at most 1024 characters, formatted as a single-quoted YAML string, with no angle brackets (`<` or `>`). Reject any rewrite that violates these bounds before running it.

## Step 5: isolate trials, re-measure, and iterate

Before Round 1, create a dedicated optimization folder under `{reports_folder}` (for example `{reports_folder}/<YYYYMMDD-HHMMSS>-<skill>-desc-opt/`) and copy `<skill-path>` into a trial subdirectory inside it. Store the fixed train/test split and the round-by-round trail in this folder.

On every round, edit only the trial copy's `SKILL.md` — never live `<skill-path>/SKILL.md` — re-measure train and test with `run_triggers.py` against the trial copy, and record the candidate description alongside both scores in the optimization folder. Continue for up to five rounds, stopping early if train reaches clean separation (all `should_trigger: true` queries fire and all `should_trigger: false` queries stay quiet) and the test score agrees, since further rounds invite overfitting.

## Step 6: pick the winner by test score

After the rounds finish, select the candidate with the best test score, not the best train score, because test measures generalization to unseen queries. Break ties on test by train score, then by the shorter, sharper description.

Report the optimization folder path, the winning description, its test score, and the full round-by-round trail (each candidate description, train score, and test score) so the choice is auditable and a human can override it. Apply the winning description back to `<skill-path>/SKILL.md` only after explicit user approval.
