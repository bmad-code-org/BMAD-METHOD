# Single Evals

Run each fixed input in a fresh context for each selected build, profile and repetition. Stage fixtures and any `state_prefix` in every arm. Install the full subject and companions only in assisted arms. Verify `bare` cannot see either. Check what loaded, what changed and what the consumer actually received. Honor supplied judge guidance.

For a settings comparison resolve the effective value and its source. Compare disposable copies with and without the override on the same inputs. Resolution alone cannot demonstrate a behavior change.

For saved `turns`, send each message verbatim after the previous reply. Keep the workspace and session unless `session` specifies `fresh`. Stage listed `install` builds before the turn. Label this scripted replay.

Freeze the outputs and transcript before grading. Give the judge only `judge_source: true` originals as source material, separately from deliverables.

Inspect each trusted `command` and run its `cmd` arguments without a shell. Give every check a fresh disposable copy of the final workspace as `{cwd}` with a copy of `../transcript.jsonl` beside it. Run there and keep the trusted checkout `{project_root}` read-only. Apply `expect_exit` (default 0), `stdout_contains`, `stdout_not_contains` and `timeout` (default 60 seconds). Distinguish broken or skipped checks from subject failures.
