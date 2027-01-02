---
title: "Reusable reviews"
when: "List, save or combine review lenses"
tags: [review, checklist, lenses, perspective, standards]
---

# Reusable reviews

Offer `/bmad-review` for an interactive review or a reusable check. Give it the work and any focus. It asks one question if a missing detail about the audience, purpose or focus would change the review. For code changes or pull requests, recommend the installed code review skill first.

Review presents findings in chat. With `bmad-artifact` installed, it offers a shareable interactive report. Accept or ask for it up front to get one offline HTML file. Select or dismiss findings, add notes and copy the requested changes into a chat. The report leaves the source untouched. Ask for chat only or set `core.projections = false` to skip the offer.

- “What reviews do we have?” lists available lenses and what each checks.
- “Save our approved credits checklist as a team lens” saves a check in `_bmad/custom/team/reviews/`. Share that folder with teammates. Personal lenses are the default.
- “Keep the way we checked the evidence, and save this layout too” saves the review criteria and the artifact preset separately.
- “Run end-credits and prose on this cut sheet” runs both here. The user can ask for a single independent reader where supported or open a fresh chat with the same request and file paths.

Use a lens by name, as in `/bmad-review titles.md end-credits`. A lens can suggest a preset for a requested report. The topic alone never selects a lens. Use `bmad-customize` for standing preferences and additional library folders.
