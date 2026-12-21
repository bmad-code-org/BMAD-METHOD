# Mode: Ideate For Me

Load this file only when an interactive user explicitly asks you to generate ideas for them. For non-interactive machine invocations with no human present, use `references/headless.md` instead.

## Scope and pacing

Match exploration depth to what the user asked for:

- **Short or bounded request** (the user asks for a quick list, a small count, or a brief reply): time-box exploration to a crisp, high-variety set across 2–3 contrasting lenses rather than running a full workshop.
- **Open-ended autonomous request** (the user wants deep, broad ideation with no tight length cap): shift across multiple creative domains (practical, experiential, inverted, constraint-driven, wildcard) and keep pushing past obvious answers until new mechanisms stop appearing.

Preserve every user-stated constraint, budget, and veto verbatim. Label model-estimated numbers or hypotheses clearly so they stay distinct from user-stated facts.

## Running the session

1. Use the topic, goal, and constraints already provided; ask one quick clarifying question only if the topic itself is missing.
2. Honor any techniques the user named. Otherwise choose fitting lenses via `uv run "{skill-root}/scripts/brain.py" --file "{workflow.brain_methods}"` (`categories`, `list --category <cat>`, `random`, and `show "<name>"` on demand), preferring `{workflow.favorite_techniques}` and merging `{workflow.additional_techniques}` via `--extra <json>` when non-empty.
3. Log the session quietly to `{doc_workspace}/ideas.md` via `uv run "{skill-root}/scripts/ideas.py" --project-root "{project-root}"` using `--input` JSON (single-quoted heredoc `--input - <<'EOF'` on POSIX shells, or `--input <json-file>` on shells without quoted heredocs) so literal `$amounts` and quotes are never expanded by the shell:
   - Create the log with `start` (`"mode": "autonomous"`) if it does not exist yet, or update `mode` with `set` if switching from another stance.
   - Log each technique shift (`"type": "technique"`) and each generated idea (`"type": "idea", "by": "coach"`).

## Delivering and handing back

- **Short or bounded request:** Present the ideas directly in chat (grouping briefly if helpful), then offer to play with any favorite together in Facilitator or Creative Partner mode — or wrap up into a finalized `ideas.md` summary and bespoke HTML keepsake (`references/finalize.md`) if they want one.
- **Full autonomous session** (or when they asked for a report or keepsake): Load `references/finalize.md` to record insights, set `status: complete`, and generate the self-contained HTML keepsake automatically (keeping other artifacts opt-in).
- **Keep going together:** If the user wants to riff on a thread after seeing your ideas, switch to Facilitator (default rules in `SKILL.md`) or Creative Partner (`references/mode-partner.md`), and reopen the log with `ideas.py set --folder "{doc_workspace}" --input -` (`{"fields": {"mode": "<facilitator|partner>", "status": "open"}}`).
