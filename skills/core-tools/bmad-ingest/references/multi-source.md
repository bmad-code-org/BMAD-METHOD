# Multi-source ingest

Ingest each original individually first so nothing is lost when combining them, then unite them into one note a person or agent can act on without opening every file.

## Target folder

Pick one folder for all notes up front: the folder the caller or user named, the obvious folder from work in progress, or `{workflow.notes_folder}`. Ignore any template's `output` folder so every per-source note and the united note sit together.

## 1. Ingest each original

For each readable original, run `Keep the raw` through `Review` from `SKILL.md`, writing its note into the shared folder and stopping before `Finish`.

- Use parallel subagents when your host supports them and there are several or long inputs; assign each input a distinct raw and note filename before launching so concurrent writes cannot collide.
- If an input is unreadable, skip it and list it at Finish rather than stopping the rest.

If the caller or user asked for separate notes only, skip to `Finish`.

## 2. Write the united note

Draft one united note in the shared folder in plain prose.

- **Filename:** `YYYY-MM-DD-<topic-slug>.md`, dated by the latest input (omit the date if none has one); append `-2`, `-3` on collision.
- **Frontmatter:** `title`, `description` (one line), `ingested` (today), `sources` (relative raw paths, or URLs when no local copy exists), and `notes` (relative per-source note paths). Omit `template`.
- **Structure:** Put main takeaways first, then supporting details under topic headings that fit the material (not a template).
- **Content and chronology:** Carry every distinct point from the per-source notes, keeping `SKILL.md`'s accuracy rules. Merge overlapping points into one entry citing every supporting raw. Read dated sources oldest to newest: when a later one updates or reverses an earlier one, give the final state and note the change, citing both raws. Put unresolved conflicts or source ambiguities under a final `## Unclear in the source` section (omit it when empty).
- **Citations:** Cite exact raw locations inline as `([<raw>](<path>) 00:12:40; [<raw2>](<path>) §3)`, linking the saved local raw for fetched URLs.

Verify every relative path in frontmatter and links resolves from the united note's folder.

## 3. Check coverage

A writer misses what it dropped or flattened while merging, so have a fresh subagent (or parallel subagents for large sets) check coverage — otherwise do a second pass yourself.

Give the reviewer the united note, the per-source notes, and the raws for spot-checking, and have it return each of these with locations:

- anything in a per-source note (decision, commitment, condition, figure, open question, or key point) that the united note dropped or distorted;
- a missing or broken citation, wrong attribution, or merge that collapsed distinct points or hid an open disagreement;
- a reversed item still shown in its earlier state or misfiled as an unresolved conflict.

Check each finding against the per-source note (and raw if needed) before editing, because reviewers raise false alarms. Fix the note and put anything still unsettled under `## Unclear in the source`.

## 4. Finish

- **Interactive:** Report the united note path (if written), each per-source note and raw path, and any skipped inputs, then run `{workflow.on_complete}` once. If the material is a rough idea, offer to invoke the `bmad-forge-idea` skill.
- **Headless:** Run `{workflow.on_complete}` once and end with one JSON object: `{"note": "<united>", "unclear": <united count>, "notes": [{"note": "<path>", "raw": "<path>", "template": "<id>", "unclear": <count>}]}`. Omit `note` and `unclear` for separate-only runs, and add `"skipped": ["<input>"]` when any inputs were skipped.
