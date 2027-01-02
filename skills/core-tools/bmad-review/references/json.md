# Structured findings

Honor the caller’s exact contract first. Otherwise return one JSON array. Use `[]` for a completed clean review. A missing input or unperformed check is an error, never a clean result.

Each finding has `lens`, `location`, `trigger_condition`, `guard_snippet` (the proposed correction or check) and `potential_consequence`. Use the lens code or `direct` for a one-off request. Preserve lens-specific fields. For `both`, include the human summary and one fenced JSON array.
