---
title: "Founder Business Record"
when: "Business record, vault record_folder, privacy"
tags: [founder, business-record, vault, privacy, config, funders]
related: [founder/idea-and-customers, founder/money]
---

# The Business Record

Nadia uses your document language for new records and keeps the language of existing files. Validation and no-save requests leave the record unchanged.

Nadia (`bmad-founder-agent-advisor`) maintains durable company facts, funders, and decisions in `{modules.founder.record_folder}` (default `{project-root}/company/`, set via `bmad setup founder`). In an Obsidian/notes vault, point it at the vault's business folder per its `AGENTS.md`.

- Facilitated outputs land in `{output_folder}` while the business record links current canonical files so numbers stay consistent across decks, updates, and models.
- **`Intake` & `Check-in`:** Nadia `Intake` distills existing company notes/decks into the business record; `Check-in` tracks open assignments across sessions.
- Whether to commit the business record to version control is the user's call given fundraising and personal privacy.
