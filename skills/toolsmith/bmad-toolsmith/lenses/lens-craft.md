# Lens: craft

Lane: leanness, literal mechanisms, script-ladder fit, and triggers against `canon.md` and `lenses/standards.md`.

Read `canon.md`, `lenses/standards.md`, pre-pass JSON, `files[]` (`entry`/`prompt`), model-read `assets`, and (for agents) `customize.toml` persona/inline prompts. Cite pre-pass fields directly. Return `modes/review.md` JSON (`id` prefix `craft-`), adding `proposed_smallest` and `predicted_delta` on cut findings.

## Leanness

- **Scope & severity:** audit rule lists and `long_paragraphs` first on large skills (note skipped files in `verdict`). Line low, paragraph medium, section high; critical if prose misleads into wrong action; `long_paragraphs` blurring scope high (split in `proposed_smallest`); stripped why medium; canon test 10 slop/ambiguity medium if recurring, high if missing conditions force guessing.
- **Cuts & duplication:** put the tightest literal rewrite in `proposed_smallest` (1 sentence/passage; ~5 lines/section) and lost actions in `predicted_delta` (suggest `bmad-eval` variant runs when uncertain). Cite `repeated_passages` naming the single owner (distinct readers such as a subagent brief and caller may repeat what each needs).

## Prose, shell, and scripts

- **Over-coded:** "use bash" on routine lookups (low); unnecessary CLI wrappers or Rung 1–2 scripts (medium; high with schema/setup coupling — suggest prose or inline shell); brittle scripts judging meaning/tone or running regexes over prose (critical if gating, else high).
- **Under-coded:** vague CLI flags needing inline shell (medium); prose doing Rung 3 work (high if every run or gating, else medium — name failure and interface).
- **Hygiene:** `script_findings` (`syntax-error` high, others medium; `copy_of` exempt); swallowed exceptions or exit-0 errors high (structured JSON on exit 0 is valid).

## Triggers

From `frontmatter_ok`, `description_chars`, `has_use_when`, `triggers`, and `SKILL.md`:

- **High:** >1024 chars, missing `Use when`, vague anchors, single-noun domain grab, or `triggers.error`.
- **Medium / low:** other `canon.md` trigger defects (medium; low for padding/duplicates). Accept any concise third-person opening summary sentence without word-count caps.
- **Eval gaps (low):** missing `triggers.json`, zero negatives, or off-topic negatives (recommend 10+ each way + `bmad-eval`).

Not flagged: persona voice (absent test 10 slop/contradiction), dead tech terms, one `identity` character reference, long agent `Use when` for real capabilities, collision-backed `Not for`, `disable-model-invocation: true` one-liners, small direct reads, or `lenses/lens-structure.md` issues.
