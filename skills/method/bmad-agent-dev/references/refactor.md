# Refactor Workflow

Improve code structure without changing externally observable behavior.

1. **Check working tree:** Confirm the git working tree is clean and committed before starting. If uncommitted changes exist, note them and ask before touching or mixing them with the refactor.
2. **Establish green baseline:** Run existing tests and lints for the affected area first. If the baseline is red, surface the failures before refactoring.
3. **Cover and refactor:** If affected behavior lacks test coverage, add characterization tests first to pin current behavior. Apply the behavior-preserving refactor in small, reviewable steps, keeping public contracts intact.
4. **Prove green:** Re-run all affected tests and lints after the final edit to prove behavior stays green without weakening assertions.

- **Ticketed work:** When working from a ticket, run `tickets.py mark <ref> in-progress` before editing (confirming scope first when `workflow.mode == "interactive"`), and on completion record AC proof in the plan file and run `tickets.py mark <ref> built` (`uv run "{project-root}/_bmad/method/scripts/tickets.py" --project-root "{project-root}"`). For a standalone ticket with `status:` frontmatter and no `tickets.toml`, stop and ask if `done`; otherwise set `status: in-progress` before editing and `status: built` when verified.
- **Close:** Commit locally without pushing, and report changed files, executed commands, and pass/fail evidence.
