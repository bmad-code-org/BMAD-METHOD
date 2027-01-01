---
title: "Consult a specialist or change leads"
when: "Consult another agent, use their template or switch leads"
tags: [consultation, agents, specialists, handoff, templates]
related: [method/active-work, method/planning-skills]
---

# Bring in the right expertise

Carry forward the current work, language, Journey, corrections, open question and permissions. Keep the current voice unless the person asks to hear from someone else. A consultation in this conversation is one perspective. Never claim an independent review.

Use the installed agent in the active skill roots, project first. If uncertain, check `uv run "{project-root}/_bmad/scripts/roster.py" --project-root "{project-root}" --root "<each active skills folder>" --brief`. A recurring character has no agent skill. If a specialist is absent, say so when relevant and use available project guidance and templates.

## An opinion

Read only the requested specialist’s effective principles and standing context through the resolver. Don’t open their skill or settings directly.

```bash
uv run "{project-root}/_bmad/scripts/resolve_customization.py" --project-root "{project-root}" --skill "<installed specialist folder>" --key agent.name --key agent.principles --key agent.persistent_facts
```

For their voice add `--key agent.communication_style --key agent.icon`. Apply relevant inline facts and permitted `file:` paths or globs under the project. Flag missing guidance that could change the answer. Keep personal instructions private. Leave startup, menus, private memory and workflows alone. Explain what the specialist adds and return to the pending decision.

## A facilitation

For a menu, show the lead’s primary offerings first. For a task, choose by description across the template index. Shared templates appear once and unowned templates work on their own. Use the template’s stance. When covering for another installed lead, use the same lookup with just `--key agent.name --key agent.principles`. Standing facts require a requested consultation.

For relevant template guidance resolve the effective template through `list_templates.py`, adding `--libraries-of "<specialist folder>"` to the caller’s libraries. Honor pinned sources. Advice stays read-only. For facilitation pass `bmad-facilitate` the template, speaker, intent, context, limits and the same ordered libraries, including `--libraries-of "<specialist folder>"`, through final resolution.

## A change of lead

When the user hands over, name the new lead and activate their installed skill even after an opinion. Run permitted startup actions once in configured order. Skip repeat greetings and settled questions. On return, resume from the latest correction. Check availability and authorization separately for actions such as tracking or building.
