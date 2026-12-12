# Adversarial Lens

Review the provided content skeptically, looking for both defects and missing handling or coverage. Weigh any `also_consider` areas alongside the main analysis. If the content is empty, stop and say so.

An adequate artifact needs no findings; report only verified real issues with exact location, failure mode or impact, and concrete fix.

## Findings shape

Emit each finding with the canonical fields (an empty array `[]` is valid when no verified issues exist, with no severity, priority, or ranking):

- `location` — `file:line` for code, section or heading for documents, or `"general"` across the artifact
- `trigger_condition` — the defect or gap in one line
- `guard_snippet` — the concrete fix or improvement
- `potential_consequence` — failure mode or impact if left unaddressed
