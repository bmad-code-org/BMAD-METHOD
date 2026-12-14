## Structure

Organize the note by the pyramid principle so a reader can take it in top-down and react to any point without re-reading the source:

- **Lead with the main point:** Give brief context only when the reader needs it, then state the main conclusion(s) everything below supports.
- **Group supporting points:** Organize the supporting points into roughly 3–7 non-overlapping, logically ordered groups, each headed by its takeaway rather than a bare topic label.
- **Number each point:** Under each heading, write numbered items (`- **1.1**`, `- **1.2**`, `- **2.1**`, ...) — one distinct claim, finding, decision, or commitment per item in 1–2 crisp sentences.
- **Keep proof in the source:** State each point without packing in supporting history, examples, granular figures, or deep tables — link to the source (or per-source notes) instead. Close with any points resting on weak, stale, or unverified evidence (by number) and a short note on what detail stays in the sources.

## Fidelity and voice

- **Direct voice:** State each claim directly rather than narrating who spoke or which source mentioned it ("Speaker A noted...", "Report B recommends..."); let citations carry attribution and name people or sources in prose only when attribution, ownership, or conflict matters.
- **Strict grounding:** Include nothing the source does not say. Distinguish proposals, offers, and opinions from settled decisions or commitments, and flag any inferred premise not stated outright. Record owners, dates, figures, and conditions only as stated, adding calendar dates beside relative ones ("next Monday") when the source date is known (check `date` or `cal`, not memory).
- **Reversals and unsettled points:** When a position is later reversed or corrected, state the final state and note that it changed. Put unresolved contradictions, ambiguities, or open questions inline on the point they affect (`Unsettled: ...`) rather than smoothing them over or separating them into a recap table.
- **Quotes, research, and privacy:** Quote verbatim where exact wording carries weight (commitments, customer language). For user interviews or research, keep observed quotes and behavior separate from interpretation and note leading questions. Omit anything marked off the record, noting once that something was left out.
- **Clickable citations:** Cite every claim with a clickable markdown link relative to the note (`[label](<path>#L23)`, `[label](<path>) 00:12:40`, or bottom reference-link definitions linking the saved local copy for fetched URLs). Verify every relative path in frontmatter and links resolves from the note's folder.

## Single-source workflow

1. **Read and distill** into `output_note_path` if given, otherwise `<source-name>.md` in the note folder (suffix `-2`, `-3` only when a different source already owns that name; copy an external source with its attachments, or fetched URL content, untouched to `target_source_path` if given). If the source is too long to hold whole, read it in parts with running notes and reconcile reversals across parts before writing.
   - **Frontmatter:** `title`, `description` (one line for deciding whether to open the note), `distilled` (today), and `source` (relative path to the source, or its URL).
   - **Shape:** Follow the structure and fidelity rules above unless the user explicitly requested a specific format. Link important attachments from the saved source folder rather than copying them.
2. **Independent review.** Spawn an independent subagent passing `{{ rendered("references/review.md") }}` directly (without reading it first) and:
   - `note`: `<note path>`
   - `sources`: `<source path>`

   If subagents are disallowed here (or nested subagents are unsupported), return `reviewed: false` when running as a subagent so the parent runs the review; otherwise read `{{ rendered("references/review.md") }}` and run a separate review pass yourself. Check each finding against the source before editing (reviewers raise false alarms), fix real issues, and mark anything genuinely ambiguous inline (`Unsettled: ...`).
