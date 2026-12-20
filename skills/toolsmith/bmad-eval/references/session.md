# Session mode: grade finished work

Don't redo the work. Start a fresh grader with the rubric; it finds its own evidence in whatever it can read, gives each check a verdict and cites what it found. This mode needs a rubric file (format in `references/eval-format.md`) and no skill, cases or harness.

1. Read `{reports_folder}` as in activation step 1 of `SKILL.md`; with no skill under test it resolves as a matrix run's does. Open the grading, which fails on a missing or unreadable rubric:

   ```
   uv run "{skill-root}/scripts/rubric.py" open "<rubric-file>" --output-dir "{reports_folder}"
   ```

2. Spawn the grader in `references/grader.md` as a fresh subagent without this conversation, restricted to reading plus writing `grading_path` where the client can enforce that. Give it the printed `rubric` and `grading_path`, `session: true`, and what the user asked to have graded. Pass a transcript or artifacts folder only as a hint when one is at hand, and never your own view of the work: the agent that did the work does not grade it, so with no way to start a fresh grader, stop and say so.

3. Count the verdicts:

   ```
   uv run "{skill-root}/scripts/rubric.py" complete "<run_dir>"
   ```

   Exit 1 lists checks with no verdict: report each as ungraded, never as passed. Exit 2 is a grading error, not a verdict.

Report each verdict with its evidence, the counts, the rubric file, the grader's rubric feedback and the path of the run folder. When no check passed or failed, say nothing could be graded.
