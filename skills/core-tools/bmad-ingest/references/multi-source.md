# Multi-source ingest

Ingest each source individually first so nothing is lost when combining them, then unite them into one note a person or agent can act on, point by point, without reopening every file.

## 1. Ingest each source

For each readable source, run `Keep the raw` through `Review` from `SKILL.md` (following its normal note-folder rules, including any template `output`) and stop before `Finish`.

- Use parallel subagents when your host supports them and there are several or long inputs; assign each input a distinct raw and note filename before launching so concurrent writes cannot collide.
- If an input is unreadable, skip it and list it at Finish rather than stopping the rest.

If the caller or user asked for separate notes only, skip to `Finish`.

## 2. Write the united note

Draft one united note in the folder the caller or user named, the obvious folder from work in progress, or `{workflow.notes_folder}` — sized for a person to read in one sitting and accept, challenge, or act on point by point.

- **Filename:** `YYYY-MM-DD-<topic-slug>.md`, dated by the latest input (omit the date if none has one); append `-2`, `-3` on collision.
- **Frontmatter:** `title`, `description` (one line), `ingested` (today), `sources` (relative raw paths, or URLs when no local copy exists), and `notes` (relative per-source note paths). Omit `template`.
- **Structure:** Organize top-down as a pyramid: brief framing when needed, the governing thought(s), and roughly 3–7 non-overlapping pillars headed as claims rather than topic labels (never a single-item orphan or a meta-pillar that only previews later sections). Under each pillar, write explicitly numbered thoughts (`- **1.1**`, `- **1.2**`, `- **2.1**`, ...) — one distinct claim, finding, decision, or commitment per item, in 1–2 crisp sentences.
- **Voice and chronology:** State each merged claim directly rather than narrating what each source says ("Report A recommends...", "Report B notes..."); let citations carry attribution and name sources in prose only when they contradict. Keep `SKILL.md`'s accuracy rules, distinguish proposals or recommendations from settled decisions, and mark any inferred premise not stated outright in a source. Merge overlapping points into one thought citing every supporting raw, reading dated sources oldest to newest so reversals show the final state and note the change.
- **Inline conflicts:** State each point once; put unresolved cross-source disagreements, open questions, and named owners directly on the thought they affect (`Unsettled: ...`) rather than in a separate recap section or table, and leave single-source ambiguities in their per-source notes.
- **Below the pyramid:** State the thought without packing in the proof: keep supporting history, examples, identifiers, granular figures, and deep tables in the per-source notes. Close with any thoughts resting on weak, stale, or unverified evidence (keyed by thought number) and a short note naming what detail was left below the pyramid.
- **Citations:** Never write a source file or `file:line` reference as plain text. Every citation must be a clickable markdown link relative to the united note — inline (`[<raw>](<path>#L23)` or `[<raw>](<path>) 00:12:40`) or via reference-link definitions (`[short:23]` with `[short:23]: <path>#L23` at the bottom) — linking the saved local raw for fetched URLs.

Verify every relative path in frontmatter and links resolves from the united note's folder.

## 3. Check coverage

A writer misses what it dropped, bundled, or flattened while merging, so have a fresh subagent (or parallel subagents for large sets) check coverage — otherwise do a second pass yourself.

Give the reviewer the united note, the per-source notes, and the raws for spot-checking, and have it return each of these with locations:

- any governing idea, decision, commitment, condition, caveat, or open question in a per-source note that the united note dropped or distorted (supporting proof, examples, and granular figures stay in the per-source notes);
- a missing or broken citation, wrong attribution, unflagged inference not stated in the sources, or bullet that bundles distinct claims, hides an open disagreement, or packs in low-level proof from a per-source note;
- a reversed item still shown in its earlier state or misfiled as an unresolved conflict.

Check each finding against the per-source note (and raw if needed) before editing, because reviewers raise false alarms. Fix the note and record any unresolved cross-source disagreement inline under the thought it affects rather than picking a side.

## 4. Finish

- **Interactive:** Report the united note path (if written), each per-source note and raw path, and any skipped inputs using the `Clickable file refs` rules in `SKILL.md`, then run `{workflow.on_complete}` once. When the note captures ideas or proposals worth pressure-testing, offer to invoke the `bmad-forge-idea` skill.
- **Headless:** Run `{workflow.on_complete}` once and end with one JSON object: `{"note": "<united>", "notes": [{"note": "<path>", "raw": "<path>", "template": "<id>", "unclear": <count>}]}`. Omit `note` for separate-only runs, and add `"skipped": ["<input>"]` when any inputs were skipped.
