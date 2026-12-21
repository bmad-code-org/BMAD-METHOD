# Resuming a Session

Load this file when the user chooses to continue an unfinished session returned by `ideas.py open`.

1. Read the chosen session's log in full at the `ideas` path returned by `open`, and bind `{doc_workspace}` to its `folder`.
2. Restore `topic`, `goal`, `status`, and `mode` from frontmatter:
   - `facilitator` (or unset): follow the default Facilitator rules in `SKILL.md`.
   - `partner`: load `references/mode-partner.md`.
   - `autonomous`: load `references/mode-autonomous.md`.
3. Reconstruct the threads from the log entries in order — including `technique` entries, `by` authorship tags, and every stated constraint, budget, or veto.
4. Reflect back in a few crisp lines where the session left off and which threads felt alive, then either ask one open question to resume momentum or load `references/finalize.md` if the user wants to wrap up.

Append all new entries to the same log via `uv run "{skill-root}/scripts/ideas.py" --project-root "{project-root}" add --folder "{doc_workspace}" --input -` (single-quoted heredoc `<<'EOF'` on POSIX shells, or `--input <json-file>` on shells without quoted heredocs) so literal `$amounts` and quotes survive intact.
