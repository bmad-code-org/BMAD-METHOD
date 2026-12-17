# Medium Review

Run a scaled fresh two-pass review over all changes since `baseline_revision` (including untracked files) and return verified findings without editing repository files here.

1. **Dispatch fresh reviewer(s):** Skip reading `{{ rendered("references/review-two-pass.md") }}` in this session and do not summarize your work (keeping reviewer prompts out of builder context and avoiding author framing bias). Launch fresh reviewer subagent(s) scaled to change size, risk, and distinct subsystems — one reviewer for a focused diff, or parallel reviewers on distinct diff-specific angles for large or multi-domain changes, deduplicating afterward. Pass only file paths and git refs:
   - `{{ rendered("references/review-two-pass.md") }}` and the resolved `{project-root}` path
   - `baseline_revision` (so the reviewer inspects changes via `git diff <baseline_revision>` and `git status`, or a saved diff file if the reviewer lacks shell access) and affected caller paths
   - `AGENTS.md`, `REVIEW.md` (if present), executed verification commands with pass/fail results (or a saved log path), and any spec or ticket path (never pasted inline, keeping Pass 1 spec-blind)
   If the selected review level names a `Reviewer target`, route reviewer subagent(s) through that target when available here; otherwise fall back to default host subagents on the session model and note the fallback.
2. **Verify and triage findings (read-only):** Treat reviewer reports as unverified claims — verify each against the code without editing files yet. Keep confirmed in-scope defects for the caller's fix pass, and record rejected false positives with 1-line reasons.
