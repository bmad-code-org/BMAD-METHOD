# Single Evals

Run each fixed input in a fresh context for each selected build, profile and repetition. Stage fixtures and any `state_prefix` in every arm. Install the full subject and companions only in assisted arms. Verify `bare` cannot see either. Check what loaded, what changed and what the consumer actually received. Honor supplied judge guidance.

For a settings comparison resolve the effective value and its source. Compare disposable copies with and without the override on the same inputs. Resolution alone cannot demonstrate a behavior change.

For saved `turns`, send each message verbatim after the previous reply. Keep the workspace and session unless `session` specifies `fresh`. Stage listed `install` builds before the turn. Label this scripted replay.

For a `command` check, inspect it first. Run only trusted checks in isolation, directly as `cmd` arguments without a shell. Substitute `{project_root}` with the trusted checkout and `{cwd}` with the trial workspace. Run there with the captured `../transcript.jsonl` available to the checker. Compare `expect_exit` (default 0), `stdout_contains` and `stdout_not_contains`. Default `timeout` is 60 seconds. Report broken or skipped checks separately from subject failures.
