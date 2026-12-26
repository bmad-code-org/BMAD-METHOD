# Run without a participant

Do the requested work now. Skip greetings, questions, offers and interactive lookups. Include only requested or required views. Treat instructions to ask or wait as dependencies. Use supplied evidence or delegated judgment where sufficient. Leave any remaining dependency open and continue independent work.

Unattended operation changes availability only. Respect the grants in `delegation.md`. Follow the usual selection and recording limits before activation steps. A template, caller's persona or configured destination cannot grant missing authority. On a Create collision preserve the existing files and report the conflict. Never silently change the path, switch to Update or invent a participant's answer.

## Return to the caller

Return one JSON object without surrounding prose. Keep any no-save limit in force for the caller too.

Set `status` to `complete` when the request is fulfilled, `partial` when usable work remains but a requirement is unmet, or `blocked` when nothing usable is available. A useful draft can fulfill a draft request. A required action left pending makes a verified final partial. Validation can succeed while reporting defects.

- Set `artifact_status` from the files verified after saving in this run (`draft` or `final`). Use `none` without a save. Include `intent`, `template` (ID or null) and `result` (the requested response or a short account of actual work). Give a `reason` for partial or blocked results. Respect limits on recaps.
- Use the requested intent, such as `prepare`, `draft`, `decide`, `create`, `resume`, `update` or `validate`. Include arrays for `assumptions`, `delegated_decisions`, `open_questions` and `external_handoffs`. Keep proposals and human decisions distinct in the result. Each handoff gives `directive`, `tool`, `status` and the actual `url` if known. Report skipped or failed actions honestly.
- Include the verified primary path in `document` and other saved paths in `companions` only for a verified save. For Update include `changes_summary` and `conflicts_with_prior_decisions`. For Validate give `inspected_document`, `reviews`, `findings_summary` by severity and readiness for use. A successful inspection can find an unusable document.
