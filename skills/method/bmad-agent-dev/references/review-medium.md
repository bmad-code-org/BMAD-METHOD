# Medium Review

Run a scaled fresh two-pass review over all changes since `baseline_revision` (including untracked files) and return verified findings without editing repository files here.

1. **Preflight the diff:** When `baseline_revision` is `NO_VCS`, pass the changed and created file paths directly; otherwise confirm changes exist since `baseline_revision` (including untracked or new files), scoping the diff to this branch's changes rather than pulled-in upstream commits if upstream was merged in.
2. **Assign medium depth:** Use one fresh reviewer for a focused diff. For independent areas, launch reviewers together by file group and explicitly assign one reviewer the contracts crossing groups. Include shared callers even on a small diff. Keep the protocol unread in the parent. Send no author summary. Pass each assignment with:
   - `{{ rendered("references/review-two-pass.md") }}` and the resolved `{project-root}` path
   - `baseline_revision` (for diff and working-tree inspection, or a saved diff file if the reviewer lacks shell access) and affected caller paths
   - `AGENTS.md`, any repo standards or guides present (`REVIEW.md`, `CODE_REVIEW_GUIDELINES.md`, `CODING_STANDARDS.md`, `CONTRIBUTING.md`, `.github/copilot-instructions.md`, `GLOSSARY.md`, `docs/adr/`), executed verification commands with pass/fail results (or a saved log path), and any spec or ticket path (never pasted inline, keeping Pass 1 spec-blind)
   If the selected review level names a `Reviewer target`, route reviewer subagent(s) through that target when available here; otherwise fall back to default host subagents on the session model and note the fallback.
3. Check each `Checked:` list against its assignment before triage. Deduplicate by root cause. Treat reviewer reports as unverified claims — verify each against the code without editing files yet. Keep confirmed in-scope defects for the caller's fix pass, and record rejected false positives with 1-line reasons.
