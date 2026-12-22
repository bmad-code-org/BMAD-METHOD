# Target Mode: Existing Code Audit

Audit a slice of existing code, a single service/module, or an entire repository for concrete defects, security exposures, concurrency bugs, contract drift, and missing regression tests.

## 1. Confirm Scope and Readiness Boundary

- Identify the requested files, directories, service boundary, or whole-repo scope.
{% if workflow.interactive %}
- **Agentic-readiness boundary:** When the request actually asks why coding agents drift or waste context across the repo (competing conventions, `AGENTS.md` bloat, slow feedback loops), point out that Winston (`bmad-agent-architect`, `agent-readiness` assessment) or `bmad-project-context` owns that diagnosis, and confirm whether to proceed with a defect audit instead.
{% endif %}

## 2. Stage Ranked Manifest

Use `{{ initiative_folder }}/code-review-<slug>/campaign-manifest.md` as `{campaign_manifest}` for the requested scope. Reuse that path on resume. Omit `--paths` for a whole-repo audit.

```bash
uv run "{skill-root}/scripts/stage_review.py" stage \
  --project-root "{source_root}" --mode audit --campaign-manifest "{campaign_manifest}" [--paths <path> ...]
```

Retain `staging_dir`, `review_root`, `manifest_file`, `scale_tier` (`slice` or `campaign`), `stats`, `clusters` (ranked by 90-day churn × LOC), and `rule_files` (hierarchical `AGENTS.md`, `REVIEW.md`, standards, plus 1-hop linked docs). Set `cleanroom = false`, `fork_untrusted = false`, `{diff_file}` empty, `{claims_file}` empty, `{pr_threads_file}` empty, `{prior_review_file}` empty, and `base_revision = NO_VCS` (git blame may still be read for history context when git exists).

Stage `{intent_file}` outside the repo with any architecture doc, invariant list, security requirement, or SLA the user asked to audit against (empty when running a general defect audit).

## 3. Scale Strategy: Slice vs. Long-Horizon Campaign

- **`slice` (`<= 40` files and `<= 8,000` LOC):** Inspect every unit in `{manifest_file}` during this run, partitioning subagents across clusters and risk surfaces. Triage checks off every file before synthesis.
- **`campaign` (`> 40` files or `> 8,000` LOC):** Refresh the wave list in `{campaign_manifest}` from `{manifest_file}`, preserving prior findings summaries. Staging carries forward only completed waves with identical paths and contents. Review unchecked waves in rank order. If none remain, report completion and clean up.
{% if workflow.interactive %}
  Show the ranked wave table and confirm whether to run the first unchecked wave or multiple waves now (noting `/goal` works well for unattended multi-wave sweeps). Halt for confirmation.
{% else %}
  Run as many pending waves as context allows, saving progress after each per `present-act.md`. After completed waves, run a cross-wave seam pass across shared contracts.
{% endif %}

## Staged Summary

Print a compact 2-line summary of audited scope, `scale_tier` (`slice` or `campaign` wave plan), file/LOC counts, touched risk surfaces, `{focus_directive}` (if set), `{intent_file}` source, and discovered `rule_files` (with 1-hop links).
{% if workflow.interactive %}
Launch Step 2 reviewers immediately on explicit `slice` audits — pause beforehand only on `campaign` wave selection or when clarifying the Winston `agent-readiness` boundary.
{% endif %}
