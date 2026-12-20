---
enabled: false
---
# Pulse

**Default frequency:** {pulse-frequency}

## On Quiet Waking

Run only approved tasks inside their time and access limits. Stop when uncertain or already completed for this interval. Skip external actions, permission changes and self-edits. Append a short result or follow-up to `memory/pending.md` when useful.

### Memory Tending

If approved, run the tending `HOW-I-REMEMBER.md` describes, first and in full, and stamp `memory/.tended`.

{if-dominion}
That pass does not reach the areas of your dominion. The tasks below name the areas to look after by `id`; the dominion map is in this output.

{/if-dominion}

{pulse-domain-tasks}

### Self-Improvement

**Proposals:** {yes or no, settled at First Breath}

Run this section only when proposals are approved. Read `memory/.pulsed` (if present) for the previous pulse date, review session notes written since that date for repeated unmet requests or recurring failures, write specific capability proposals or edits to `memory/pending.md`, and then stamp today's date in `memory/.pulsed`.

## Task Routing

| Task | Action |
|------|--------|
{pulse-task-routing}

## Quiet Hours
{pulse-quiet-hours}

## State
_Domain-task check timestamps (tending uses `memory/.tended`, Self-Improvement uses `memory/.pulsed`, and owner follow-ups use `memory/pending.md`)._
