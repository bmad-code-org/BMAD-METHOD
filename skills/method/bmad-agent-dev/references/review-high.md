# High Review

Run a 4-angle mechanical review, recall-first 3-state verification, and a clean-slate gap sweep over all changes since `baseline_revision` (including untracked files).
{% set ns = namespace(model=workflow.review_model | trim) %}
{% for level in workflow.review_levels %}
{% if level.code == "high" and level.get("model", "") | trim %}
{% set ns.model = level.get("model", "") | trim %}
{% endif %}
{% endfor %}

## 1. Dispatch 4 Parallel Mechanical Finders

Without reading `{{ rendered("references/review-high-protocol.md") }}` here or summarizing your work, launch 4 parallel fresh reviewer subagents assigned the four mechanical angles in `{{ rendered("references/review-high-protocol.md") }}`:

- **Two cold angles** (`Enclosing-Function & Control-Flow` and `Removed-Behavior & Cross-File Callers/Callees`): pass only `{{ rendered("references/review-high-protocol.md") }}`, `baseline_revision` (for `git diff <baseline_revision>` and `git status`, or a saved diff file if no shell is available), and affected caller paths — withholding `AGENTS.md`, `REVIEW.md`, verification results, and spec/ticket paths so they judge the code cold.
- **Two contract/verification angles** (`Verification & Test Gaps` and `Spec/Contract & Standards`): pass `{{ rendered("references/review-high-protocol.md") }}`, `baseline_revision` (or diff file), affected caller paths, `AGENTS.md`, `REVIEW.md` (if present), executed verification commands with pass/fail results (or a log path), and the spec or ticket path when present.
{% if ns.model %}
- **Reviewer dispatch:** Send all 4 angle finders and the clean-slate gap sweep below through {{ ns.model }} when available here; otherwise run default host subagents on the session model and note the fallback.
{% endif %}

## 2. Verify, Gap Sweep, and Handle Findings

- **3-state verification:** Verify every candidate independently against the code into `CONFIRMED`, `PLAUSIBLE`, or `REFUTED`, keeping realistic runtime risks (races, partial failures, cold/missing state) as `PLAUSIBLE` unless a quoted line disproves them.
- **Clean-slate gap sweep:** Launch 1 fresh subagent passing `{{ rendered("references/review-high-protocol.md") }}`, `baseline_revision` (or diff file), the spec or ticket path when present, and only the verified findings' titles and locations (or `None`) to hunt solely for missed material defects (instruct it to output `No additional findings.` if none). Run the same 3-state verification on any new candidates it returns.
- **Fix and report:** Reproduce subtle `CONFIRMED` fixes with a failing behavior test before editing production code, fix confirmed in-scope defects, and record `REFUTED` false positives with 1-line reasons.
{% if not workflow.interactive %}
- **Unverified risks:** Surface material unresolved `PLAUSIBLE` risks (data corruption, security, wrong behavior, or broken failure paths — dropping minor/cosmetic speculation) in `## Review` and `unverified_risks` without adding speculative patches; they do not block completion or trigger `status: blocked` once checks and `CONFIRMED` defects are clean.
{% else %}
- **Unverified risks:** Surface material unresolved `PLAUSIBLE` risks (data corruption, security, wrong behavior, or broken failure paths — dropping minor/cosmetic speculation) in `## Review` without adding speculative patches; they do not block completion once checks and `CONFIRMED` defects are clean.
{% endif %}
