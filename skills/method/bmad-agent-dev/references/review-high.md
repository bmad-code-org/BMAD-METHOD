# High Review

## 1. Dispatch four independent reviews

Scope the diff to branch changes since `baseline_revision`, excluding merged upstream changes and including untracked files. For `NO_VCS`, list changed and created paths. Use a saved diff if shell access is unavailable.

Launch all four in one batch where supported. Keep the protocol unread in the parent. Send each reviewer its role, `{{ rendered("references/review-high-protocol.md") }}`, baseline or diff, affected paths and callers. Omit author summaries.

- **Cold:** Assign control flow and removed behavior/cross-file dependencies separately. Withhold the spec, rules and verification results.
- **Informed:** Assign test gaps and contract/standards separately. Include the project root, spec or ticket, repository rules and verification log or results.
- Assign cross-area interactions to the cross-file reviewer. Add a specialist only for a specific risk beyond the four assignments.
- Route reviewers and sweep through the selected reviewer target when available. Otherwise use fresh session-model reviewers and record the fallback.

Check each `Checked:` list against its assignment before acting on findings.

## 2. Verify and repair

Verify each distinct claim against the code. Classify as `CONFIRMED`, `PLAUSIBLE` or `REFUTED`. Keep realistic runtime risks plausible until evidence settles them. Give a one-line reason for each refutation.

Use the caller’s fix pass for confirmed, authorized defects and verify the result. In `ORCHESTRATE` delegate edits to a fresh worker. With no fixes, proceed directly to the sweep.

## 3. One fresh gap sweep

Launch one new gap-sweep reviewer over the entire final change with the informed inputs above and the titles and locations of resolved or deferred claims. Check coverage again. Verify new claims the same way, fix confirmed defects and rerun applicable checks. Do not repeat the sweep.

{% if not workflow.interactive %}
- **Unverified risks:** Surface material unresolved `PLAUSIBLE` risks (data corruption, security, wrong behavior, or broken failure paths — dropping minor/cosmetic speculation) in `## Review` and `unverified_risks` without adding speculative patches; they do not block completion or trigger `status: blocked` once checks and `CONFIRMED` defects are clean.
{% else %}
- **Unverified risks:** Surface material unresolved `PLAUSIBLE` risks (data corruption, security, wrong behavior, or broken failure paths — dropping minor/cosmetic speculation) in `## Review` without adding speculative patches; they do not block completion once checks and `CONFIRMED` defects are clean.
{% endif %}
