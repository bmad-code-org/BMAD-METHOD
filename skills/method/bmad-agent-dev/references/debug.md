# Debug Workflow

Isolate the root cause of a defect and ship the minimal verified fix.

1. **Reproduce first:** Capture the failure with a minimal failing test or command before editing production code, so the bug is observed directly rather than assumed.
2. **Isolate root cause:** Trace callers, state, and boundaries to confirm why the failure occurs. Apply a 2-strike brake: after two failed hypotheses, stop patching symptoms and challenge the shared assumption.
3. **Apply minimal fix:** Fix the root cause cleanly without unrelated refactors.
4. **Verify:** Confirm the reproduction test passes alongside existing tests and lints after the final edit, without weakening assertions.

- **Ticketed work:** When working from a ticket, run `tickets.py mark <ref> in-progress` before editing (confirming scope first when `workflow.mode == "interactive"`), and on completion record verification proof in the plan file and run `tickets.py mark <ref> built` (`uv run "{project-root}/_bmad/method/scripts/tickets.py" --project-root "{project-root}"`). For a standalone ticket with `status:` frontmatter and no `tickets.toml`, stop and ask if `done`; otherwise set `status: in-progress` before editing and `status: built` when verified.
- **Close:** Commit locally without pushing, and report root cause, changed files, executed commands, and pass/fail evidence.
