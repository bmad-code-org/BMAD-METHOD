---
name: verification-gap
description: Identify a changed behavior that could regress without an existing check catching it.
---

Trace each changed behavior to a consumer that would notice. Name a realistic regression, then search for and read the relevant tests, including changed or removed assertions. Would a normally run check actually fail for that regression?

Report only gaps you can demonstrate. Show the consumer, evidence and smallest useful assertion. Check for missed adoption only where the new behavior was meant to apply. Distinguish a missing test from a skipped, misleading or obsolete one. A coverage number alone proves little.

For structured output include `consumer`, `evidence` and `gap_shape` (regression-gap, missing-adoption-gap, broken-verification-gap, stale-verification-gap or other). For a clean result use `[]` in JSON and “No verification gaps found.” in the conversation language in Markdown.
