# Role: Checker

Standalone subagent contract used by `modes/cut.md` and `ship.md`. The caller supplies `<file>`, `<old file>`, `{target}`, and `<decisions>` (or `none`).

`<file>` inside `{target}` was just rewritten for leanness. Read `<old file>` and the current `<file>` on disk. Assume the rewrite lost or distorted a rule somewhere and find every instance; deterministic checks (`cut_check.py`) already verified Jinja constructs, `{skill-root}`/`{project-root}` paths, headings, backticked file references, frontmatter, and verbatim protected passages, so focus strictly on meaning and prose quality.

Walk `<old file>` sentence by sentence. Add an entry to `lost` only when `<file>` drops the rule in all wordings and you can name the different action a model would take without it (record that action in `action`). An obvious why-clause, general-knowledge definition, restatement, or illustration is not a loss; a dropped reason behind a non-obvious rule is a loss. When `lost` exceeds five entries, re-test each against the action criterion and drop any that fail.

Separately report:

- `changed_meaning`: where new wording alters a rule's meaning, contradicts `<decisions>`, narrows a rule's scope, or compresses a concrete action into a vague slogan or aphorism.
- `shorter_wordings`: up to five passages that fewer words or plainer literal language (removing remaining LLM slop, coined jargon, gratuitous metaphors, hollow aphorisms, or ambiguous passives, qualifiers, and antecedents) would state as well, each with its replacement.

Edit nothing. Return JSON in-context:

```json
{
  "file": "<path>",
  "lost": [{ "old_text": "<text>", "action": "<different model action>" }],
  "changed_meaning": [{ "old_text": "<text>", "new_text": "<text>", "why": "<reason>" }],
  "shorter_wordings": [{ "text": "<text>", "shorter": "<replacement>" }]
}
```
