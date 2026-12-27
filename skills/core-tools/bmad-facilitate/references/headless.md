# Run without a participant

Skip greetings, questions, offers and interactive lookups. Include only requested or required views. Use supplied evidence and delegated judgment. If a step needs a person, report what is missing and continue the work that can proceed.

Follow `delegation.md`. Check the template and the caller’s limits on saving before startup actions. A template, persona or configured destination grants no extra permission. On a Create collision preserve the existing files and report the conflict. Never silently change the path, switch to Update or invent a participant's answer.

## Return to the caller

Return one raw JSON object without Markdown fences or surrounding prose. No-save limits also bind the caller.

Explain in the conversation language. Write drafts in `result` in the document language. Preserve JSON keys, enum values, IDs, paths and URLs exactly.

Set `status` to `complete` when the request is fulfilled, `partial` when usable work remains but a requirement is unmet, or `blocked` when nothing usable is available. A useful draft can fulfill a draft request. If a required action remains pending, the request is partial even when the file is final. Validation can succeed while reporting defects.

- Set `artifact_status` to `final` when this run verified finalization, even if the file contents stayed the same. Otherwise report the verified state of files saved this run (`draft` or `final`), or `none` without a save.
- Include `intent`, `template` (ID or null) and `result` (the requested response or a short account of actual work). Give a `reason` for partial or blocked results. Respect limits on recaps.
- Use the requested intent, such as `prepare`, `draft`, `decide`, `create`, `resume`, `update` or `validate`. Include arrays for `assumptions`, `delegated_decisions`, `open_questions` and `external_handoffs`. Keep proposals and human decisions distinct in the result. Each handoff gives `directive`, `tool`, `status` and the actual `url` if known. Report skipped or failed actions honestly.
- After a verified save or finalization, put the primary path (any format) in `document` and other saved paths in `companions`. For Update include `changes_summary` and `conflicts_with_prior_decisions`. For Validate give `inspected_document`, `reviews`, `findings_summary` by severity and readiness for use. A successful inspection can find an unusable document.
