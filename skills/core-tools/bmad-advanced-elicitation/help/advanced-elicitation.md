---
title: "Advanced Elicitation"
when: "Scene, Direct, methods and reviews"
tags: [advanced-elicitation, ae, scene, direct, critique, pre-mortem, revision]
related: [bmad-party-mode/party-mode, bmad-customize/customization]
---

# Advanced Elicitation

At any point in a conversation, say “AE” or “advanced elicitation” to reconsider the last answer. Name a passage or decision to change the scope. A method name alone doesn't select AE.

If the project needs setup, AE offers to run `bmad setup` and waits for your approval. A project with no named agents can still use Scene.

## See the discovery or get the answer

- **Scene** is the default. Familiar agents or invented characters play out a consequence in a few lines. AE proposes a concrete improvement and leaves the choice with you. To join the discussion, say “Party Mode, let’s debate that change.”
- **AE direct** gives the improved answer without dialogue. If the original holds up, AE explains why. Ask for just the result to skip the explanation too.
- Set `workflow.default_mode` to `direct` or `scene` with `bmad-customize`. “AE show me” requests a scene for one turn.

## Steer the challenge

“AE again” tries a different angle. “AE 3 direct” tries three approaches and returns one answer. “AE 3 show me” gives a short exchange per approach.

Ask “AE, what can I try?” to browse categories in a picker or in chat. Choose one or mix several. Pick from a few matching methods or ask for a surprise. Name a method like pre-mortem to go straight to it. Set `default_methods` or `additional_methods` through `bmad-customize`.

## Review a document

“Advanced elicitation on the proposal, section 4” starts a full review. AE picks three challenges by default and uses independent readers when available. It discloses local review. Accept all, select numbered changes, redirect or reject. The source stays intact until you accept.

File reviews and requested reports use `{output_folder}/{active_initiative}/elicitation-<topic>/` by default. An unset initiative drops out of the path. Say “chat only” to skip saving.
