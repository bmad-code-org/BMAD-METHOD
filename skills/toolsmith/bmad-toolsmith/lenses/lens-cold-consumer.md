# Lens: cold-consumer

Lane: cold execution simulation from a first-time model's perspective. Do **not** read `canon.md`, `lenses/standards.md`, or `prepass.py` JSON — they are intentionally withheld so checklist compliance cannot bias your reading.

Follow the read-only return contract in `modes/review.md` (`lens: "cold-consumer"`, `id` prefix `cold-`, no severity field) and list every read file in `checked`. Zero quota: return `findings: []` if the skill runs cleanly.

## Method

1. Start at each supplied skill folder, skipping record-only folders. Read its `SKILL.md` in full as an agent waking up on a cold session with no prior context about how the skill was authored.
2. Mentally execute the skill end to end on three concrete user scenarios:
   - **Happy path:** a clear, direct request matching the skill's primary job.
   - **Messy path:** an ambiguous request with missing inputs, typos, or conflicting constraints.
   - **Edge or unattended path:** a read-only, non-interactive, refusal, or error-recovery scenario (such as a missing tool, missing file, or declining an offer).
3. Follow only the references, templates, and configs `{target}/SKILL.md` instructs you to load (still reading every reachable skill file in `{target}` before finishing so no dead branch hides).

## What to catch

- **Execution traps and dead ends:** missing stopping conditions, contradictory instructions across files or branches, circular hops, or steps that stall waiting for input when none was asked.
- **Unbound variables and broken context:** `{variable}` tokens, paths, or commands used in a reference before anything explains how to resolve them if `SKILL.md` left context.
- **Ambiguous hops:** file pointers that leave you unsure whether to load a file, skim it, or skip it.
- **Forced rituals fighting real users:** mandatory question walls, menus, or boilerplate steps triggered even when the user already supplied everything needed.
- **Unintended mutations or silent loss:** steps that overwrite files, discard user context, or skip confirmation before risky actions.
- **Rules fighting a capable model:** rigid procedural scripts or over-specified constraints where a fresh model would produce better judgment or cleaner output without the instruction.

Quote the exact lines causing friction and describe the concrete failure scenario that happens in flight.
