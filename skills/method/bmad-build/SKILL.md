---
name: bmad-build
description: 'Deprecated: use bmad-agent-dev instead. Slash-command alias forwarding directly to Amelia (bmad-agent-dev).'
disable-model-invocation: true
---

Tell the user in one sentence that `/bmad-build` is deprecated and replaced by `bmad-agent-dev` (Amelia), then invoke the `bmad-agent-dev` skill directly with the user's full request intact.

Preserve every ticket reference, plan path, specification, and mode intent from the request — pass `auto` or unattended intent straight through to `bmad-agent-dev`.

If the user asks about existing `_bmad/custom/bmad-build*.toml` overrides, point them to the `bmad-customize` skill to migrate transferable keys to `_bmad/custom/bmad-agent-dev*.toml`.
