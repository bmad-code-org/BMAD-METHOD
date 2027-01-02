---
title: "Party Mode, Characters and Memory"
when: "Parties, custom casts, memory, subagents, rosters"
tags: [party-mode, personas, roster, focus-group, memory, subagents, custom-parties]
related: [core-tools/modules, bmad-advanced-elicitation/advanced-elicitation]
---

# Party Mode

Each turn names its speaker. 🎉 appears once per message after the first speaker’s icon or on opening narration. Customize a guest through `workflow.party_members` by code and set `icon` to a symbol, label or `""`.

`bmad-party-mode` convenes multiple personas to argue trade-offs, stress-test a draft, or run a customer focus group. It debates options rather than verifying facts or ranking severity.

## Room casts & custom parties

- **Default cast.** Installed agents bring their effective style and principles. Invite a recurring character by name or choose a party. A party-specific override applies only in that context.
- **Custom parties:** Ask party mode to create a party or build a focus group from notes; it writes to `_bmad/custom/` (team-committed or personal `.user.toml`).
- **Independent voices:** One model voicing all personas tends toward consensus; ask for `"party mode with subagents"` when genuine divergence matters (costs more tokens).

## Memory

- The installed-agent room follows `party_memory`, on by default. Each named party remembers only when its own `memory = true`. Ad hoc casts start fresh.
- If your default party is unavailable, choose another or create one. Editing a named party saves your complete version of the group. Agent voices still follow their current settings.
- Each remembered room names its file on entry. Go off the record to skip recall and saving. Clearing a room requires confirmation of both current and legacy memory paths.
- Skills can supply recurring characters in `workflow.party_members` and named parties in `workflow.party_groups` (`core-tools/modules`).
