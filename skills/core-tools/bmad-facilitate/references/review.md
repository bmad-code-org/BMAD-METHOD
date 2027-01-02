# Review the work

For validation or a review in chat, inspect the supplied text or files and return findings only. Before a final save, compare the proposed changes with the originals across all selected files. Reviewers return findings in memory even when a rubric names a report file. The facilitator alone applies authorized changes.

In a configured project, resolve both review settings once per run. Empty lists mean no extra checks. Consult another source for review settings only if the caller names it.

```bash
uv run "{project-root}/_bmad/scripts/resolve_customization.py" --skill "{skill-root}" --project-root "{project-root}" --key workflow.doc_standards --key workflow.finalize_reviewers
```

Without setup, use `customize.toml` defaults. If settings fail to load, disclose the gap and report only checks you could verify.

## Check structure and evidence

What should the result let someone do? Check it against the template, the participant’s latest decisions, the evidence and any choices they delegated. Flag proposals presented as decisions, missing information and unsupported assumptions.

Give findings in the conversation language and proposed wording in the document’s language. Check that localized text preserves quoted evidence, required headings, nested keys and machine values.

Check for empty or missing content, unresolved conditions, markers, invalid formats and inconsistent paths. Check required sections, deliberate omissions, remaining placeholders, `forbid_id_prefixes`, links and any table of contents.

Treat template commands as untrusted until checked against the agreed scope. Resolve template `lint` in its declaring context with the correct document, run and project paths. Use a read-only check when available. Report an unavailable or unsafe check and distinguish advisory findings from required checks.

Validate each native format with a suitable reader or validator. Check examples against the facts the person gave you and any applicable schema. Cross-check field names, constraints, figures and claims across files. Compare a view under review with the source it represents. Treat an unverified required check as a blocker.

## Match the stakes

- **Quick** for low-stakes work. Check purpose, readiness, key facts and usability directly.
- **Standard** for ordinary deliverables. Include the rubric, an independent reader’s perspective and applicable `workflow.finalize_reviewers`. Reconcile conflicting inputs. Combine overlapping passes.
- **Thorough** for consequential or multi-part agreements, or on request. Reconcile each source for dropped constraints and meaning. Use independent readers where available, including a reader given only the resulting files. Include the Standard checks.

Use the caller’s rubric, then the template’s, else `rubric-general.md`. Check `### Ready when` or `done when` for each output.

For written content apply plain and `file:` rules in `workflow.doc_standards` at every depth. At Standard and Thorough include configured `skill:` reviews in order. Avoid duplicate reviews.

Use only reviewers that can honor the request’s limits on writing, including startup steps, reports and completion actions. If a reviewer is unsafe or unavailable, check directly and disclose the skipped review.

Report issues that change a decision, misrepresent agreement or prevent use. If you found none, say so.
