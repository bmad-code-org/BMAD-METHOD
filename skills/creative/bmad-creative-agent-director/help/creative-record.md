---
title: "The Creative Record (Voice Bible, Blacklist, Canon)"
when: "Clio record: voice bible, blacklist, canon"
tags: [creative, record, voice-bible, exemplars, blacklist, canon, braindumps, threads]
related: [creative/writing-and-voice, creative/visuals-and-decks]
---

# The Creative Record

Clio (`bmad-creative-agent-director`) keeps durable identity and anti-slop context in `{modules.creative.record_folder}` (default `{project-root}/creative/`):

- `creator.md` & `audience.md`: creator focus, pushiness preference, and audience skepticism.
- `exemplars/`: 3–5 real finished pieces (`YYYY-MM-DD-<slug>.md`) grounding `voice-bible.md` (project-local, `~/.bmad/voice-bible.md`, or `modules.creative.voice_guide`).
- `blacklist.md`: deterministic regex rules enforced by `creative_lint.py` plus manual anti-slop checks, growing append-only via `RETRO`.
- `canon.md`, `threads.md`, `braindumps/`: settled lore/rules/killed angles, live sparks, and raw verbatim captures.
