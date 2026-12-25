# Run without a participant

Do the requested work now. Skip greetings, questions, offers and interactive lookups. Include only requested or required views. Treat instructions to ask or wait as dependencies. Use supplied evidence or delegated judgment where sufficient. Leave any remaining dependency open and continue independent work.

Unattended operation changes availability only. Respect the grants in `delegation.md`. Follow the usual selection and recording limits before activation steps. A template, caller's persona or configured destination cannot grant missing authority. On a Create collision preserve the existing files and report the conflict. Never silently change the path, switch to Update or invent a participant's answer.

## Return to the caller

Use `completion.md` in full, including on a first-turn block. Return one JSON object without surrounding prose. Keep any no-save limit in force for the caller too.

- Use the checked `status` and `artifact_status` (`none`, `draft` or `final` for this run's verified files). Include `intent`, `template` (ID or null) and `result` (the requested response or a short account of actual work). Give a `reason` for partial or blocked results. Respect limits on recaps.
- Use the requested intent, such as `prepare`, `draft`, `decide`, `create`, `resume`, `update` or `validate`. Include arrays for `assumptions`, `delegated_decisions`, `open_questions` and `external_handoffs`. Keep proposals and human decisions distinct in the result. Each handoff gives `directive`, `tool`, `status` and the actual `url` if known. Report skipped or failed actions honestly.
- Copy `document` and `companions` only from a checked save. For Update include `changes_summary` and `conflicts_with_prior_decisions`. For Validate give `inspected_document`, `reviews`, `findings_summary` by severity and readiness for use. A successful inspection can find an unusable document.
