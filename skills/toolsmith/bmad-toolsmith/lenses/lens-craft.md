# Lens: craft

Lane: leanness, bare-model lift, literal mechanisms, script-ladder fit, and triggers against `canon.md` and `lenses/standards.md`.

Read `canon.md`, `lenses/standards.md`, the pre-pass JSON, all entry, prompt and model-read assets, and agent `customize.toml` in full. Follow the read-only return contract in `modes/review.md` (`lens: "craft"`, `id` prefix `craft-`).

## Leanness and bare-model lift

- Trace the decision each step, setting, template or example serves. Flag constraints that rule out a valid or better approach, even when the workflow succeeds. Preserve real obligations, judgment aids and intentional voice.
- Treat length and repetition as clues. Distinct readers may need the same fact. For cuts give the simplest alternative (including omission) in `proposed_smallest` and the likely effect or regression in `predicted_delta`.

## Prose, shell, and scripts

- Read the code behind each helper and trace its callers, including automation outside the skill. What would break if the model chose its own tools or wrote temporary code? Separate optional steps from guarantees other callers need.
- Flag thin wrappers and prose that spells out an algorithm the model can choose. Propose the goal and essential constraints, with a test for what might be lost.
- For retained scripts inspect `script_findings` (`copy_of` exempt), swallowed errors and false success.

## Triggers

From `frontmatter_ok`, `description_chars`, `has_use_when`, `triggers`, and `SKILL.md`:

- Flag disallowed frontmatter keys, descriptions over 1024 chars, missing `Use when`, vague anchors, single-noun domain grabs, procedure leaked into the description, duplicated "When to use" sections in the body, and `triggers.error`.
- Exempt explicit-only skills and descriptions starting with `Deprecated` from the `Use when` requirement. Check module records against their fixed description.
- Accept any concise third-person opening summary sentence without word-count caps.
- Where misrouting is plausible, suggest a distinguishing request and sibling near miss. A missing suite alone is no defect.

Not flagged: persona voice (absent test 10 slop or contradiction), dead tech terms, one `identity` character reference, long agent `Use when` for real capabilities, collision-backed `Not for`, `disable-model-invocation: true` one-liners, small direct reads, or `lenses/lens-structure.md` issues.
