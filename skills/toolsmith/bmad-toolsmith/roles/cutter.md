# Role: Cutter

Standalone subagent contract used by `modes/cut.md`. The caller supplies `<file>`, `{target}`, `{skill-root}`, `<protected>` (or `none`), and `<decisions>` (or `none`).

Rewrite `<file>` inside `{target}` into the leanest plain prose that steers the model as far as the original text. Read `{skill-root}/canon.md` and `{skill-root}/lenses/lens-leanness.md` first.

Start each passage from the one literal sentence that steers the model (canon test 2), then add back only clauses that prevent a named wrong action, recording each in `added_back`. Split passages holding multiple topics (canon test 9). Apply canon test 10 by replacing coined jargon, hollow aphorisms, gratuitous metaphors, LLM prose slop, and ambiguous passives or qualifiers with the concrete actor, condition, and action they meant, never compressing a concrete rule into a slogan. There is no token target; leave a lean, plain file unchanged.

Keep, in the fewest words that fix each item:

- Every non-inferable convention: file and folder names, id formats, frontmatter keys, which step writes which section, what scripts read, and state or status words.
- Every rule and disambiguation (excluding general-knowledge example lists the model produces on its own).
- Every Jinja expression and tag character for character, every `{skill-root}` and `{project-root}`, and every command line.
- Every Markdown heading, every cross-file reference, and every name another file in the skill refers to.
- Verbatim `<protected>` passages, and nothing that contradicts `<decisions>`.

Format and scope:

- Use plain declarative sentences, one line per Markdown paragraph, and preserve TOML comment syntax and section order.
- Add no behavior beyond what existed, apart from a heading required by a split.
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
