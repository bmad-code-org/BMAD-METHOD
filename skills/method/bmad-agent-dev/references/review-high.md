# High Review

Run 4 parallel focused reviewers, 3-state verification, one verified fix pass, and a post-fix fresh gap sweep over all changes since `baseline_revision` (including untracked files).

## 1. Dispatch 4 Parallel Focused Reviewers

When `baseline_revision` is `NO_VCS`, skip Git checks and pass the changed and created file paths directly; otherwise preflight `baseline_revision` (`git rev-parse`, verifying non-empty diff or `git ls-files --others --exclude-standard`, using `git diff --merge-base <baseline_revision>` when upstream commits were merged into this branch so unrelated commits stay out).

Do not load `{{ rendered("references/review-high-protocol.md") }}` into the builder session, and pass no author summary or reassuring framing (such as "simple fix" or "only touched X") — that preserves reviewer independence and keeps builder context clean. Launch 4 parallel fresh reviewer subagents assigned the four review angles in `{{ rendered("references/review-high-protocol.md") }}`:

- **Two cold angles** (`Enclosing-Function & Control-Flow` and `Removed-Behavior & Cross-File Callers/Callees`): pass only `{{ rendered("references/review-high-protocol.md") }}`, `baseline_revision` (for diff inspection and `git status`, or a saved diff file if no shell is available), and affected caller paths — withholding `AGENTS.md`, repo review guides, verification results, and spec or ticket paths so they judge the code cold.
- **Two contract/verification angles** (`Verification & Test Gaps` and `Spec/Contract & Standards`): pass `{{ rendered("references/review-high-protocol.md") }}`, the resolved `{project-root}` path, `baseline_revision` (or diff file), affected caller paths, `AGENTS.md`, any repo standards or guides present (`REVIEW.md`, `CODE_REVIEW_GUIDELINES.md`, `CODING_STANDARDS.md`, `CONTRIBUTING.md`, `.github/copilot-instructions.md`, `GLOSSARY.md`, `docs/adr/`), executed verification commands with pass/fail results (or a log path), and the spec or ticket path when present.
- **Model routing:** If the selected review level names a `Reviewer target`, send all 4 angle reviewers and the gap sweep below through that target when available here; otherwise run default host subagents on the session model and note the fallback.

## 2. Verify Findings and Apply Fixes

- **3-state verification:** Verify every candidate independently against the code into `CONFIRMED`, `PLAUSIBLE`, or `REFUTED`, keeping realistic runtime risks (races, partial failures, cold/missing state) as `PLAUSIBLE` unless a quoted line disproves them.
- **Apply confirmed fixes first:** Fix every sub-part of every `CONFIRMED` in-scope finding in one pass (proving subtle defects with a failing behavior test before editing production code), then re-run verification checks and ensure they pass. In `ORCHESTRATE`, delegate this fix pass to a fresh fix worker rather than editing in the parent session. If no `CONFIRMED` in-scope findings exist, proceed directly to Section 3.

## 3. Post-Fix Fresh Gap Sweep

- **Sweep the final diff:** Launch 1 fresh subagent over all post-fix changes since `baseline_revision`, passing `{{ rendered("references/review-high-protocol.md") }}`, the resolved `{project-root}` path, `baseline_revision` (or diff file), the spec or ticket path when present, `AGENTS.md` and any repo standards guides present (`REVIEW.md`, `CODING_STANDARDS.md`, `CONTRIBUTING.md`, `GLOSSARY.md`, `docs/adr/`), and the brief titles and locations of resolved or `PLAUSIBLE` findings (or `None`). Instruct it to hunt solely for missed material defects or regressions and weak assertions introduced by the fix pass, outputting `No additional findings.` if none remain.
- **Close remaining defects:** Run the same 3-state verification on any new candidates. If any `CONFIRMED` in-scope defect surfaces, fix it (or delegate to a fresh fix worker in `ORCHESTRATE`) and re-run verification checks until green. Record all `REFUTED` false positives with 1-line reasons.
{% if not workflow.interactive %}
- **Unverified risks:** Surface material unresolved `PLAUSIBLE` risks (data corruption, security, wrong behavior, or broken failure paths — dropping minor/cosmetic speculation) in `## Review` and `unverified_risks` without adding speculative patches; they do not block completion or trigger `status: blocked` once checks and `CONFIRMED` defects are clean.
{% else %}
- **Unverified risks:** Surface material unresolved `PLAUSIBLE` risks (data corruption, security, wrong behavior, or broken failure paths — dropping minor/cosmetic speculation) in `## Review` without adding speculative patches; they do not block completion once checks and `CONFIRMED` defects are clean.
{% endif %}
