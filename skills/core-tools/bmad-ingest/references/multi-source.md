# Multi-source ingest

When given two or more separate originals, preserve and extract every source first so nothing is lost during synthesis, then unite them into one top-down note a human reader or agent can act on without opening every file.

## Target folder

Pick one shared notes folder before processing any input, using the first applicable rule from `SKILL.md` under `Write the note` (rules 1, 2, or 4): a folder named by the caller or user, an obvious folder from work in progress, or `{workflow.notes_folder}`. Ignore any template `output` setting so every per-source note and the united note sit in the same folder.

## 1. Ingest each original

Order dated inputs chronologically from earliest to latest (placing undated inputs after them) so later changes are easy to trace. For each readable original, run `Keep the raw` through `Review` from `SKILL.md`, writing its per-source note into the shared folder and stopping before `Finish`.

- **Parallelism:** When handling several or long originals, run the per-input passes in parallel subagents if your host supports them; otherwise process inputs sequentially. Before launching parallel subagents, assign each input distinct target raw and per-source note filenames alongside the shared folder and resolved configuration so concurrent writes cannot collide.
- **Unreadable inputs:** If an input cannot be read while at least one other succeeds, skip it and record its name for Finish. If no input is readable, stop and report the failure explicitly.

This step is complete when every readable original has its archived raw and reviewed per-source note saved in the shared folder.

Uniting is the default. If the caller or user asks for separate notes only, skip steps 2 and 3 and go straight to `Finish`.

## 2. Write the united note

Draft one N+1th note in the shared folder for a human reader who needs the full picture across all sources. Write in plain language — concrete words, minimal jargon, and no decorative metaphors.

- **Filename:** `YYYY-MM-DD-<topic-slug>.md`, using the latest input date across the originals (omit the date prefix if none carries a date). On any collision in the shared folder, including with a per-source note, append `-2`, `-3`, and so on.
- **Frontmatter:** Include `title`, `description` (one line so a reader knows whether to open it), `ingested` (today), `sources` (YAML list of relative raw paths, or URLs when no local copy was saved), and `notes` (YAML list of relative paths to the per-source notes). Omit `template`.
- **Structure:** Organize top-down in a pyramid structure (main takeaways first, down to supporting details) using flexible topic headings that fit the material rather than any single-source template's headings. End with `## Unclear in the source` only when unsettled items remain.
- **Deduplication and chronology:** Collect every distinct point across the per-source notes, keeping the item accuracy rules from `SKILL.md` (`Write the note`). Merge shared points into one entry citing every supporting raw. When a later dated input explicitly reverses or updates an earlier one, state the final state and note the change, citing both raws. Put only unresolved disagreements or source ambiguities under `## Unclear in the source`.
- **Citations:** Cite exact raw locations inline as `([<raw>](<path>) 00:12:40; [<raw2>](<path>) §3)`. For fetched URLs, link the saved local copy in `{workflow.raw_folder}` so citations stay verifiable.

Verify that every entry in `sources`, every entry in `notes`, and every inline citation or attachment link resolves from the united note's folder before moving on.

## 3. Check coverage

A writer misses points it dropped or flattened while merging, so run an independent coverage check: a fresh subagent when your host supports them — or sharded parallel subagents splitting the per-source notes into batches when the set is large — and otherwise a dedicated second pass of your own.

Give each checker the united note, its assigned per-source notes, and access to the raws for spot-checking. Have it return each of these with locations:

- any distinct point, decision, commitment, condition, figure, or open question present in a per-source note that the united note dropped or distorted;
- any missing or broken citation, misattributed statement, or bad merge that conflated distinct points or erased an open disagreement;
- any chronological reversal still shown in its earlier state or misfiled as an unresolved conflict.

Verify each finding against the per-source note — spot-checking the raw when needed — before editing, because checkers raise false alarms. Update the united note, move anything genuinely unsettled into `## Unclear in the source`, and re-verify every relative link you changed.

## 4. Finish

- **Interactive run:** Report the united note's path (when written), every per-source note path with its raw path, and any skipped unreadable inputs. Run `{workflow.on_complete}` once. Only when the material is a rough idea the user wants pressure-tested, add one plain-English sentence offering to invoke the `bmad-forge-idea` skill.
- **Headless run:** Ask nothing, run `{workflow.on_complete}` once, and output one JSON object: `{"note": "<united>", "unclear": <united count>, "notes": [{"note": "<path>", "raw": "<path>", "template": "<id>", "unclear": <count>}]}`. Omit `note` and `unclear` when separate notes only were requested, and add `"skipped": ["<input>"]` when any unreadable inputs were skipped.
