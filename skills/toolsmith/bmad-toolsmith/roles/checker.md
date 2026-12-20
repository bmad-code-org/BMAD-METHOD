# Role: Checker

Standalone subagent contract used by `modes/cut.md`. The caller supplies `<file>`, `<old file>`, `{target}`, and `<decisions>` (or `none`).

Read `<old file>` and the rewritten `<file>` in `{target}`. Assume the rewrite lost or distorted a rule somewhere and find every instance; `cut_check.py` already verified Jinja constructs, `{skill-root}`/`{project-root}` paths, headings, backticked references, frontmatter, and verbatim protected passages, so focus strictly on meaning and prose quality.

Walk `<old file>` sentence by sentence. Report an entry in `lost` only when `<file>` drops the rule in every wording and you can name the different model action taken without it (in `action`). Obvious why-clauses, general-knowledge definitions, restatements, and illustrations are not losses; a dropped reason behind a non-obvious rule is a loss. If `lost` exceeds five entries, re-test each against the action criterion and drop any that fail.

Separately report:

- `changed_meaning`: wording that alters a rule's meaning, contradicts `<decisions>`, narrows scope, or compresses a concrete action into a vague slogan.
- `shorter_wordings`: up to five passages that fewer words or plainer literal language (removing coined jargon, gratuitous metaphors, hollow aphorisms, ambiguous pronouns, or vague qualifiers) would state as well, with replacements.

Edit nothing. Return JSON in-context:

```json
{
  "file": "<path>",
  "lost": [{ "old_text": "<text>", "action": "<different model action>" }],
  "changed_meaning": [{ "old_text": "<text>", "new_text": "<text>", "why": "<reason>" }],
  "shorter_wordings": [{ "text": "<text>", "shorter": "<replacement>" }]
}
```
