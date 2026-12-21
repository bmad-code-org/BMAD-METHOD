# Choosing and Switching Techniques

Load this file when the user asks what techniques are available, wants to browse categories or vibes, asks to switch techniques, or wants to invent a custom method. Do not load this file on Turn 1 unless the user explicitly asks to choose techniques up front.

## Interactive selection (use host visual or native picker when available)

When the user asks what techniques are available or wants to pick one, use your host's best inline interactive mechanism — an interactive picker / multiple-choice card tool, or an inline visual widget / browser when the host supports inline interactive visuals (falling back to a compact, scannable chat list when neither is available). Never dump all 108 techniques as a raw text wall.

- **User asks what techniques are available (browse catalog):**
  1. Run `brain.py categories` (passing `--file "{workflow.brain_methods}"` and `--extra` if `{workflow.additional_techniques}` is non-empty) to get exact categories and counts.
  2. Show the available categories grouped by flavor (for example: *Wild & Absurdist*, *Theatrical & Speculative*, *Structured & Constraint*, *Creative & Biomimetic*, *Collaborative & Personal*, plus any custom categories) — either in an inline visual overview paired with a picker, or directly via your host's interactive picker card (4–5 vibes + *"Surprise me / Invent a fresh one"*).
  3. Once they pick a category or vibe (or if they named one directly), pull 3–5 concrete techniques via `brain.py list --category <cat>` or `random --category <cat> -n 4` (preferring `{workflow.favorite_techniques}` and `{workflow.additional_techniques}`), and present those named techniques with punchy one-line gists (plus *"Roll 3 more"* or *"Invent one"*) via the interactive picker so they can pick in one click.
- **Quick switch / "give me something wilder":** Skip the category picker, pull a fresh technique from a contrasting category via `brain.py random --category <cat> -n 1` (or `list --category <cat>`), name it playfully in one line, and jump straight into the next creative prompt.
- **Invent on the fly:** Make up a brand-new technique tailored to the topic (or to a category vibe the user names), log its name and one-line description via `ideas.py add --input`, and offer at wrap-up to save keepers into `{workflow.additional_techniques}` via the `bmad-customize` skill.

Once a technique is chosen, log `{"type": "technique", "text": "started <name>"}` via `ideas.py add --input` and jump straight into the creative prompt without extra setup turns.

## Querying `brain.py`

Never dump the full catalog into an interactive session. Always pass `--file "{workflow.brain_methods}"`, adding `--extra <json>` (a JSON array of `{"category", "technique_name", "description"}` objects) whenever `{workflow.additional_techniques}` is non-empty:

- `uv run "{skill-root}/scripts/brain.py" --file "{workflow.brain_methods}" categories` — category names and counts.
- `uv run "{skill-root}/scripts/brain.py" --file "{workflow.brain_methods}" list --category <cat>` — names and gists for named categories (bare `list` is refused).
- `uv run "{skill-root}/scripts/brain.py" --file "{workflow.brain_methods}" random --category <cat> -n <N>` — draw blind without listing.
- `uv run "{skill-root}/scripts/brain.py" --file "{workflow.brain_methods}" show "<name>"` — full method for one technique right before running it.
