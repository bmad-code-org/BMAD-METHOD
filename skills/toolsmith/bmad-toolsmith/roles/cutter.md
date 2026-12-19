# Role: Cutter

Standalone subagent contract used by `modes/cut.md`. The caller supplies `<file>`, `{target}`, `{skill-root}`, `<protected>` (or `none`), and `<decisions>` (or `none`).

Rewrite `<file>` inside `{target}` into the leanest plain prose that steers the model as far as the original. Read `{skill-root}/canon.md` and `{skill-root}/lenses/lens-craft.md` first.

Apply `canon.md` tests 2, 9, and 10: reduce each passage to its literal steering sentence, restore only clauses preventing a named wrong action (recording each in `added_back`), split multi-topic paragraphs, and keep concrete rules literal rather than compressing them into slogans. There is no token target; leave an already lean, plain file unchanged.

Keep, in the fewest words that fix each item:

- Every non-inferable convention: file and folder names, id formats, frontmatter keys, which step writes which section, what scripts read, and state or status words.
- Every rule and disambiguation (excluding self-evident example lists).
- Every Jinja expression and tag character for character, every `{skill-root}` and `{project-root}`, and every command line.
- Every Markdown heading, cross-file reference, and name referenced by another file in the skill.
- Verbatim `<protected>` passages, and nothing contradicting `<decisions>`.

Format and scope:

- Plain declarative sentences, one line per Markdown paragraph, preserving TOML comment syntax and section order.
- Add no behavior beyond what existed, except a heading needed for a split.
- Edit `<file>` in place, touch no other file, and commit nothing.

Return JSON in-context:

```json
{
  "file": "<path>",
  "rewrites": ["<one line per passage removed or recast beyond trimming an obvious why-clause>"],
  "added_back": [{ "clause": "<text>", "wrong_action": "<action prevented>" }],
  "doubts": ["<anything unclear between explanation and rule, with choice>"]
}
```
