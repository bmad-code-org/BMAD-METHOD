## Plan the collection

Use a fresh `<note folder>/.distill/<topic>.json` state file for each collection, reusing it only for updates and resumes. Only the parent writes it. Save a fresh inventory even for a single input on this route.

Run `uv run "{skill-root}/scripts/collection.py" "<state>" plan "<inventory>" --context "{{ rendered("workflow.md") }}" --threshold {{ workflow.size_threshold_kb }}`. Repeat `--context` for loaded fact files. Use `--per-file` to split every directory into files and `--notes-only` to suppress the overview when requested. The queue groups each directory below {{ workflow.size_threshold_kb }} kB unless split per file.

## Process the queue

{% if workflow.subagents != "none" %}
Spawn one subagent per readable source in bounded batches with fresh context (no inherited history). Allocate each writer one slot and reserve a second for it only if it may spawn a reviewer. If unavailable, run the same brief yourself.
{% else %}
Process each source sequentially using this brief.
{% endif %}
Fill in absolute paths, omit absent fields and assign a distinct unused note path unless the plan permits reuse.

> Read `{{ rendered("references/source-note.md") }}` in full and follow it.
>
> - `source` = `<file or directory>`
> - `selected_files` = `<only the inventory members of this directory>`
> - `output_note_path` = `<note path>`
{% if workflow.purpose == "auto" %}
> - `purpose` = choose coordination for stated decisions or outstanding actions, understanding otherwise
{% else %}
> - `purpose` = `{{ workflow.purpose }}`
{% endif %}
{% if workflow.subagents != "none" %}
> - `review_slot` = `<reserved or defer to parent>`
{% endif %}
> - `original_url` = `<original URL>`
> - `extracted_text` = `<extractions paired with originals>`

Checkpoint each note as soon as it returns, before starting the next item or batch, with `uv run "{skill-root}/scripts/collection.py" "<state>" record verified "<note>"`. Add `--source "<local copy>"` for URLs and `--temporary "<extraction folder>"` when applicable.

For `reviewed: false`, record `written` instead. Read `{{ rendered("references/source-note.md") }}` in full, arrange its review as parent, then record `verified`. A verified checkpoint requires completed review, corrections and passing mechanical checks.

Isolate failures and retry affected items. If work remains incomplete, preserve checkpoints, identify failed inputs and return the state path for resume. In headless mode return `{"status":"incomplete","state":"<path>","failed":["<input>"]}`. Do not present a partial synthesis as complete.

If only one note results or only per-source notes were requested, skip to Finish. Otherwise read `{{ rendered("references/distill.md") }}` in full for synthesis. When verified bodies total at least {{ workflow.size_threshold_kb * 1000 }} bytes or exceed available context, also read `{{ rendered("references/hierarchical.md") }}` in full.

{% include "references/combine.md" %}

Checkpoint each synthesis as verified before using it as an input.

## Finish

Require `uv run "{skill-root}/scripts/collection.py" "<state>" finish --final "<combined note>"` to pass. Omit `--final` for per-source output alone.

- **Interactive:** Report only `Distilled: [<combined note title>](path)` or, without a combined note, one line each: `Distilled: [source](path) — <description in ≤30 tokens> — into [note](path)`. List skipped inputs and preserved edits or orphaned notes when applicable.
- **Headless:** Return the finish JSON with `notes`, optional `note`, `unsettled` and `intermediate`. Add arrays `skipped`, `protected` and `orphaned` when applicable.
