# Design for a decision

Start with a real failure or desired outcome. Pair it with a case where the behavior should differ. To test recovery, change a fact mid-conversation or withdraw permission. To measure lift, compare the skill to a bare model. For regressions, compare versions on the same tasks. Repeat when variability matters.

## Reusable definitions

For saved runs and resume, check the suite and nearby staging instructions. Preserve the selected entry and frozen inputs. For portable runs read `references/records.md` in full before resuming.

For authoring, read the relevant schema and example in full. Keep IDs stable and unique. Resolve definition links relative to their owner. Check inline and linked rubrics against `schemas/rubric.schema.json`.

- `schemas/cases.schema.json` and `assets/cases.json` for fixed inputs.
- `schemas/gauntlet.schema.json` and `assets/gauntlet.json` for Ghost Evals. Use `brief_file` for longer private briefs.
- `references/triggers.md` for discovery.
- `schemas/suite.schema.json` and `assets/suite.json` to combine definitions. Select by entry ID or tag, then case IDs, gauntlet suite IDs or one-based query rows as strings. Omission selects all within the entry.

For local fixtures check the approved project root first, then the definition folder. Reject escapes. Stage distinct destinations inside each trial. Freeze identical inputs across arms. Check references, counts and criteria. Preserve gauntlet pairings. Apply the request, entry overrides, definition, personal and team settings, then shipped defaults in that order. Omit `access` for normal host tools. An explicit restriction replaces inherited settings within actual permissions. For design alone give the editable plan and trial count.
