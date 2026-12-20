# Lens: craft

Lane: leanness, bare-model lift, literal mechanisms, script-ladder fit, and triggers against `canon.md` and `lenses/standards.md`.

Load and read `canon.md`, `lenses/standards.md`, pre-pass JSON, every `files[]` (`entry`/`prompt`) file, every model-read asset, and (for agents) `customize.toml` persona/inline prompts in full. Read every target file without skipping, cite pre-pass fields directly, and follow `modes/review.md`'s read-only return contract (`lens: "craft"`, `id` prefix `craft-`), adding `proposed_smallest` and `predicted_delta` on cut proposals.

## Leanness and bare-model lift

- Classify required contracts, behavior hypotheses and editorial defaults. For a proposed cut identify the reader and the case that could regress. Look for correction handling, consequential boundaries and examples teaching judgment.
- Show how a phrase or dense paragraph could mislead a reader. Preserve non-obvious reasons and intentional voice. Treat length and repetition as inspection cues.
- **Cuts and duplication:** put the tightest literal rewrite in `proposed_smallest` (one sentence per passage or ~5 lines per section) and state what actions could change in `predicted_delta` (recommending a `bmad-eval` baseline or variant check when uncertain). Cite `repeated_passages` naming the single owning file (distinct readers such as a subagent brief and its caller may repeat what each needs).

## Prose, shell, and scripts

- **Over-coded:** flag "use bash" on routine lookups, unnecessary CLI wrappers or Rung 1–2 Python scripts (recommend goal prose or a 1-line inline shell command instead of just adding PEP 723 or tests), and brittle scripts judging meaning/tone or running regexes over semi-structured prose (recommend deleting them).
- **Under-coded:** flag vague CLI flags needing inline shell commands, and prose doing repeated Rung 3 deterministic work (name the failure mode and script interface).
- **Hygiene:** cite `script_findings` (`copy_of` exempt) and flag swallowed exceptions and failures that exit zero, even when reported as JSON.

## Triggers

From `frontmatter_ok`, `description_chars`, `has_use_when`, `triggers`, and `SKILL.md`:

- Flag disallowed frontmatter keys, descriptions over 1024 chars, missing `Use when`, vague anchors, single-noun domain grabs, procedure leaked into the description, duplicated "When to use" sections in the body, and `triggers.error`.
- Accept any concise third-person opening summary sentence without word-count caps.
- Note eval gaps when `triggers.json` is absent, has zero negatives, or uses off-topic negatives (recommend 10+ queries each way via `bmad-eval`).

Not flagged: persona voice (absent test 10 slop or contradiction), dead tech terms, one `identity` character reference, long agent `Use when` for real capabilities, collision-backed `Not for`, `disable-model-invocation: true` one-liners, small direct reads, or `lenses/lens-structure.md` issues.
