# Wrap-Up: Synthesis, Durable Markdown, and Keepsake

Load this file when the user wants to finish the session, or at the end of a full autonomous run. `{doc_workspace}/ideas.md` is the canonical record; read it in full before synthesizing so early and buried entries are not missed.

Match wrap-up weight to the session: keep short or casual sessions crisp, and do not push extra files when the user only wants a quick chat synthesis.

## Synthesis and durable Markdown (`ideas.md`)

Keep the record’s language and `## Session Log` heading. Summarize in the conversation language.

In Facilitator mode, synthesis is the one place your own pattern-finding is welcome; in Creative Partner and Ideate-for-me, continue with the same authorship transparency.

1. **Mirror the user's ideas first** (in Facilitator and Creative Partner). Reflect a vivid sampling of *their* ideas — deliberately including odd or early entries alongside recent favorites, using `(by user)` tags where coach ideas are also present — and ask what connections or standout directions they see.
2. **Add non-obvious links.** Surface connections across threads (an early idea solving a later tension, two ideas that combine cleanly, a quiet wildcard). Preserve every user-stated constraint, budget, and veto verbatim, and keep model-suggested estimates distinct from user-stated facts.
3. **Check sharp open questions before finalizing** (interactive runs only, skipped when the user asked for a fast/immediate wrap-up or nothing consequential is open). If a few key forks remain undecided (such as title, tone, or core trade-offs), offer them briefly in one pass using your host's native interactive picker when available (always allowing *"Leave open for now"*). Log any decisions via `ideas.py add --input` (`"type": "decision", "by": "user"`); keep anything still undecided for `open_questions` below.
4. **Finalize `ideas.md` as the lean durable handoff.** Log any closing synthesis insights via `ideas.py add --input` (`{"type": "insight", "text": "..."}`). Then run `ideas.py finalize` to prepend a clear **Final Summary** (stating concretely what the chosen idea is, plus secondary pairings, preserved constraints/vetoes, and open questions) and a deterministic **line-numbered Table of Contents** above the preserved `## Session Log`. That command sets `status: complete` so `open` stops offering it for resume, even when the user declines every visual artifact below:

```bash
uv run "{skill-root}/scripts/ideas.py" --project-root "{project-root}" finalize --folder "{doc_workspace}" --input - <<'EOF'
{
  "summary": "Clear 1-3 sentence statement of what the chosen idea actually is and why it fits.",
  "chosen": ["Primary chosen idea or direction"],
  "secondary": ["Strong secondary or pairing threads"],
  "constraints": ["Verbatim budgets, deadlines, guardrails, and vetoes"],
  "open_questions": ["Remaining decisions to resolve next"]
}
EOF
```

(Use `--input <json-file>` on shells without quoted heredocs.) Because `ideas.md` stays lean and indexed by exact line ranges, downstream skills and agents can read the TOC and jump directly to `## Final Summary` or any specific technique block without loading raw bloat.

## Visual keepsake and optional artifacts

In Facilitator and Creative Partner, extra artifacts beyond `ideas.md` are opt-in: offer them briefly (recommending the bespoke HTML keepsake as the fun default — using your host's native interactive picker when available, otherwise a short list in chat) and generate only what the user chooses. In full Ideate-for-me and headless runs, produce the HTML keepsake automatically (and `{workflow.output_folder_name}.md` when requested).

### Bespoke HTML keepsake (`{doc_workspace}/brainstorm.html`)

This is a **genuine, wild, bespoke creative artifact — never a polite report poured into a generic card template.** There is no fixed template on purpose: a children's game, a supply-chain rethink, and Christmas gifts brainstormed through *Alien Anthropologist* should look like completely different universes.

- **Fuse BOTH the subject's world AND the specific techniques used.** Let the topic's full visual identity collide playfully with the techniques from `ideas.md` (for example, Christmas gifts + an alien technique = falling snow under a glowing UFO tractor beam, vintage holiday ornaments crashing into extraterrestrial field notes). Go all-in on palette, typography, iconography, and humor.
- **Give each technique its own visual treatment.** Invent a distinct layout, visual motif, or interactive widget for each technique phase rather than repeating identical text boxes, distinguish user vs. coach ideas where both appear, and build up to the chosen winner and synthesis as a memorable climax. Surface only items still listed under `## Open Questions` as explorable options.
- **Bring motion, custom art, and optional sound.** Include custom inline SVGs, CSS or Canvas animations (such as particles, snowfall, interactive flips, dials, or reveals), and — when it elevates the theme — an opt-in **Web Audio API sound or synthesized music toggle** (muted by default until clicked, with zero external audio files).
- **Use generated images when available.** Before spawning the keepsake subagent (since subagents cannot spawn subagents), check whether your environment provides an image-generation tool or subagent (such as `image-generator` or an image-capable tool). When one is available, generate 1–3 fun bespoke illustrations fusing the subject and techniques, save them inside `{doc_workspace}/` (or pass them to be embedded cleanly as data URIs or sibling image files), and tell the keepsake subagent their paths so it weaves them into the hero, technique scenes, or winning-idea reveal. When no image tool is available, go bold with rich custom inline SVG illustrations and Canvas art.
- **Keep it self-contained.** Inline all CSS and JS with zero external CDN links or fonts. Open it (or share its path) once complete.

Delegate the HTML generation to a subagent given only: the keepsake spec above, `{doc_workspace}/ideas.md` (read in full as its sole source), any generated image paths you created for it, the output path `{doc_workspace}/brainstorm.html`, and `"return only the written file path."`

### Other optional artifacts

- **Standalone intent doc (`{doc_workspace}/{workflow.output_folder_name}.md`):** Only when the user or a headless caller wants a separate slim extract apart from the finalized `ideas.md` (confirm which threads to include unless autonomous or headless). Delegate to a subagent reading `{doc_workspace}/ideas.md` in full.
- **Context-fitting formats:** Offer tailored options only when they fit the topic (such as a one-pager, pitch outline, shopping/experiment checklist, or slide deck) built from `{doc_workspace}/ideas.md`.

## After wrap-up

- If invented techniques worked well, offer to save keepers to `{workflow.additional_techniques}` via the `bmad-customize` skill.
- Execute each `{workflow.external_handoffs}` directive in order, surfacing returned URLs or IDs (if a named tool is unavailable, skip and flag it; local files remain intact).
- Share produced file paths (`ideas.md` and any generated artifacts) and run `{workflow.on_complete}` if non-empty.
- If the user asks where to take the outcome next in their installed modules, invoke the `bmad` skill to suggest next steps.
