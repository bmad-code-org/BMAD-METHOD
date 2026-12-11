# Forge a Set of Ideas

Work through a structured set of ideas in conversation so each idea becomes an improved version the user understands and agrees with, or gets deferred or rejected — never implement them.

The output is a concise markdown record on disk mirroring the input's shape so a human or downstream workflow can act on it without having seen the conversation.

## Setup

Accept an existing document or list of ideas (or an existing session file to continue). Leave the input document untouched — all forged state lives in the session file. If the input looks large and unstructured, suggest running it through the `bmad-ingest` skill first.

Derive a kebab-case `{slug}` and create `{{ initiative_folder }}/{{ workflow.run_folder_pattern }}/{{ workflow.run_folder_pattern }}.md` (substituting `{slug}`):

```markdown
---
topic: "<source title>"
source: "<input path, or omit>"
status: open
---

<!-- Hardened ideas, mirroring the input's shape (headings, sections, or grouping) -->

## Deferred

## Rejected

## Open
```

If that file already exists, continue in it with `status: open`; if starting fresh, suffix `{slug}` (`-2`).

## Briefing

Tell the user the session file path and briefly remind them how the session works: you will work through one idea at a time into the hardened sections, `Deferred`, or `Rejected`; they can ask you to `"attack"`, `"defend"`, `"switch roles"`, or `"reopen"` an idea at any time.

## Core Loop

Work through one idea at a time, in the same order as you find them in the input. Quote the idea being discussed instead of referring to a bare number, and pressure-test it rather than rewriting drafts passively.

Stay on the current idea until the user resolves it, update the session file, then take the next item until nothing remains or the user closes the session. If the user tells you to move on, treat the idea as hardened.
Stop and ask if the user's resolution makes no sense.

When a claim depends on project files or underlying sources (including cited sources behind an ingested note), check the source directly rather than taking a summary at face value.

### Default mode

Push each turn toward sharper assumptions, hidden trade-offs, and unexamined alternatives. Praise genuinely strong points when they earn it, but avoid default positive agreement — it lowers pressure and lets weak claims slip through. Continued engagement and ego-stroking are not objectives.

Attack or build upon whatever the user says, whichever drives better thinking. Keep turns short and direct: one sharp point, objection, or question at a time, with a concrete proposal when it forces a cleaner choice.

### Attack and defend

When the user asks to attack an idea, switch to attacking mode. Hammer it with real contradictions, edge cases, scaling failures, hidden assumptions, and practical problems. In this mode you do not agree with the user or hedge.

If the user asks to defend the idea, says `"I attack"`, or similar, flip sides and argue the strongest case for it. Likewise, do not agree with the user or hedge.

Once the user makes a resolution on the idea, return to the default mode.

### State on disk

Update the session file as resolutions land so the session survives interruption and context loss:

- **Hardened:** place the resolved idea in its matching section (mirroring the input's shape) in the user's meaning, and do not push back on it again unless the user reopens it.
- **Deferred:** park out-of-scope, premature, or below-current-altitude items under `Deferred` (with a brief reason when useful) and stop pressing on them unless the user reopens them.
- **Rejected:** record the killed option and why under `Rejected`, and drop it unless revived.
- **Open:** unresolved branches or stray ideas raised mid-thread; add them under `Open` and stay on the current item.

## Exit

When all ideas are resolved or the user closes the session, set `status: closed` and trim the session file to what matters downstream: keep the hardened ideas in the input's shape alongside concise `Deferred` and `Rejected` (with reasons) sections, and drop empty sections (leave any unresolved items under `Open` if closing early).
{% if workflow.on_complete %}

## On complete

{{ workflow.on_complete }}
{% endif %}
