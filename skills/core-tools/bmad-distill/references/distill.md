## Structure

Organize the note by the pyramid principle so a reader can take it in top-down and react to any point without re-reading the source:

- **Lead with the main point:** Give brief context only when the reader needs it, then state the main conclusion(s) everything below supports.
- **Group supporting points:** Organize the supporting points into roughly 3–7 non-overlapping, logically ordered groups, each headed by its takeaway rather than a bare topic label.
- **Number each point:** Under each heading, write numbered points (`- **1.1**`, `- **1.2**`, `- **2.1**`, ...) — one distinct claim, finding, decision, or commitment per point in 1–2 crisp sentences.
- **Keep supporting detail in the source:** State each point without packing in supporting history, examples, granular figures, or deep tables — link to the source (or per-source notes) instead. Close with any points resting on weak, stale, or unverified evidence (by number) and a short note on what supporting detail stays in the sources.

## Fidelity and voice

- **Direct voice:** State each point directly rather than narrating who spoke or which source mentioned it; let citations carry attribution and name people or sources in prose only when attribution, ownership, or conflict matters.
- **Strict grounding:** Include nothing the source does not say. Distinguish proposals, offers, and opinions from settled decisions or commitments, and flag any inferred premise not stated outright. Record owners, dates, figures, and conditions only as stated, adding calendar dates beside relative ones ("next Monday") when the source date is known. Compute date math via shell.
- **Reversals and unsettled points:** When a position is later reversed or corrected, state the final state and note that it changed. Put unresolved contradictions, ambiguities, or open questions inline on the point they affect (`Unsettled: ...`) rather than smoothing them over or separating them into a recap table.
- **Quotes:** Quote verbatim where exact wording carries weight (commitments, customer language).
- **Clickable citations:** Cite every point with a clickable markdown link relative to the note (`[label](<path>#L23)` or `[label](<path>) 00:12:40`).

## Single-source workflow

1. **Read and distill** into `output_note_path` if given, otherwise `<source-name>.md` in the note folder (suffix `-2`, `-3` only when a different source already owns that name; copy an external source with its attachments, or fetched URL content, untouched to `target_source_path` if given).
   - **Frontmatter:** `title`, `description` (one line for deciding whether to open the note), `distilled` (today), and `source` (relative path to the source, or its URL).
   - **Attachments:** Link important attachments from the sources folder rather than copying them into the note folder.
2. **Independent review.** Spawn an independent subagent passing `{{ rendered("references/review.md") }}` directly (without reading it first) and:
   - `note`: `<note path>`
   - `sources`: `<source path>`

   If subagents are disallowed here (or nested subagents are unsupported), return `reviewed: false` when running as a subagent so the parent runs the review; otherwise read `{{ rendered("references/review.md") }}` and run a separate review pass yourself. Check each finding against the source before editing, fix real issues, and mark anything genuinely ambiguous inline (`Unsettled: ...`).
